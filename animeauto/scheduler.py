# -*- coding: utf-8 -*-
"""Background scheduler: feed refresh, subscription checks and automatic downloads."""
import logging
import threading
from datetime import timedelta

from .matcher import (
    build_episode_key,
    keywords_for,
    rank_release,
    release_matches,
)
from .sources import (
    SOURCE_INFO,
    SOURCE_ORDER,
    SourceError,
    fetch_releases,
)
from .util import iso_now, parse_iso, to_iso, truncate, utcnow

log = logging.getLogger("animeauto.scheduler")


class Scheduler(threading.Thread):
    def __init__(self, runtime):
        super().__init__(name="anime-scheduler", daemon=True)
        self.rt = runtime
        self._stop_event = threading.Event()
        self._wake = threading.Event()
        self._lock = threading.RLock()
        self._feed_lock = threading.Lock()
        self._pending_ids = {}
        self._pending_all = None
        self._pending_feed = False
        self._auto_sub_due = utcnow()
        self._auto_feed_due = utcnow()
        self._state = {
            "busy": False,
            "current": "",
            "last_sub_run": None,
            "last_sub_success": None,
            "last_feed_run": None,
            "last_feed_success": None,
            "last_error": "",
            "sources": {
                source: {"ok": None, "count": None, "error": "", "at": None}
                for source in SOURCE_ORDER
            },
        }
        self._started_at = None

    # ------------------------------------------------------------------ public controls
    def start(self):
        self._started_at = iso_now()
        # Always perform an initial feed refresh and subscription scan immediately.
        with self._lock:
            self._auto_sub_due = utcnow()
            self._auto_feed_due = utcnow()
        super().start()

    def stop(self):
        self._stop_event.set()
        self._wake.set()

    def request_scan(self, sub_id=None, backfill=False):
        with self._lock:
            if sub_id is None:
                self._pending_all = bool(self._pending_all) or bool(backfill)
            else:
                self._pending_ids[int(sub_id)] = bool(self._pending_ids.get(int(sub_id))) or bool(backfill)
        self._wake.set()

    def request_feed(self):
        with self._lock:
            self._pending_feed = True
        self._wake.set()

    def on_settings_changed(self, changed):
        now = utcnow()
        if not self.is_alive():
            # Settings saved before the thread starts must not postpone the initial run.
            return
        with self._lock:
            if "scheduler_enabled" in changed and self.rt.bool_setting("scheduler_enabled"):
                self._auto_sub_due = now
                self._auto_feed_due = now
            if "poll_interval_minutes" in changed:
                self._auto_sub_due = now + timedelta(minutes=self.rt.int_setting("poll_interval_minutes"))
            if "feed_refresh_minutes" in changed:
                self._auto_feed_due = now + timedelta(minutes=self.rt.int_setting("feed_refresh_minutes"))
        self._wake.set()

    # ------------------------------------------------------------------ status
    def has_pending(self):
        with self._lock:
            return self._pending_all is not None or bool(self._pending_ids) or self._pending_feed

    def pending_snapshot(self):
        with self._lock:
            return {
                "all": self._pending_all is not None,
                "subscriptions": len(self._pending_ids),
                "feed": bool(self._pending_feed),
            }

    def _set_busy(self, busy, current=""):
        with self._lock:
            self._state["busy"] = bool(busy)
            self._state["current"] = current if busy else ""

    def _set_source_status(self, source, ok, count=None, error=""):
        with self._lock:
            self._state["sources"][source] = {
                "ok": bool(ok),
                "count": count,
                "error": truncate(error or "", 300),
                "at": iso_now(),
            }

    def status(self):
        with self._lock:
            enabled = self.rt.bool_setting("scheduler_enabled")
            alive = self.is_alive()
            pending = {
                "all": self._pending_all is not None,
                "subscriptions": len(self._pending_ids),
                "feed": bool(self._pending_feed),
            }
            data = dict(self._state)
            data["sources"] = {key: dict(val) for key, val in self._state["sources"].items()}
            data["pending"] = pending
            data["has_pending"] = pending["all"] or pending["feed"] or bool(pending["subscriptions"])
            data["enabled"] = enabled
            data["thread_alive"] = alive
            data["started_at"] = self._started_at
            data["next_sub_run"] = to_iso(self._auto_sub_due) if enabled and alive else None
            data["next_feed_run"] = to_iso(self._auto_feed_due) if enabled and alive else None
            data["busy"] = self._state["busy"]
            data["current"] = self._state["current"]
        return data

    # ------------------------------------------------------------------ thread loop
    def run(self):
        log.info("Scheduler thread started")
        while not self._stop_event.is_set():
            try:
                pending = self._take_pending()
                if pending["all"] is not None or pending["ids"] or pending["feed"]:
                    self._run_pending(pending)
                    continue

                enabled = self.rt.bool_setting("scheduler_enabled")
                now = utcnow()
                wait_seconds = 30.0
                if enabled:
                    with self._lock:
                        sub_due = self._auto_sub_due
                        feed_due = self._auto_feed_due
                    if now >= sub_due:
                        self._scan_all(manual=False)
                        with self._lock:
                            self._auto_sub_due = utcnow() + timedelta(minutes=self.rt.int_setting("poll_interval_minutes"))
                        wait_seconds = 0
                        continue
                    if now >= feed_due:
                        self.refresh_feed(manual=False)
                        with self._lock:
                            self._auto_feed_due = utcnow() + timedelta(minutes=self.rt.int_setting("feed_refresh_minutes"))
                        wait_seconds = 0
                        continue
                    wait_seconds = max(1.0, min((sub_due - now).total_seconds(), (feed_due - now).total_seconds(), 300.0))
                self._wake.wait(wait_seconds)
                self._wake.clear()
            except Exception as exc:  # keep the scheduler alive across unexpected errors
                log.exception("Scheduler loop error")
                with self._lock:
                    self._state["last_error"] = truncate(str(exc), 400)
                self._set_busy(False)
                self._stop_event.wait(2.0)
        log.info("Scheduler thread stopped")

    def _take_pending(self):
        with self._lock:
            all_flag = self._pending_all
            ids = dict(self._pending_ids)
            feed = self._pending_feed
            self._pending_all = None
            self._pending_ids = {}
            self._pending_feed = False
        return {"all": all_flag, "ids": ids, "feed": feed}

    def _run_pending(self, pending):
        if pending["all"] is not None:
            self._scan_all(force_backfill=bool(pending["all"]), manual=True)
            with self._lock:
                self._auto_sub_due = utcnow() + timedelta(minutes=self.rt.int_setting("poll_interval_minutes"))
        else:
            for sub_id, backfill in sorted(pending["ids"].items()):
                self.scan_subscription(sub_id, force_backfill=backfill)
        if pending["feed"]:
            self.refresh_feed(manual=True)
            with self._lock:
                self._auto_feed_due = utcnow() + timedelta(minutes=self.rt.int_setting("feed_refresh_minutes"))

    # ------------------------------------------------------------------ feeds
    def refresh_feed(self, manual=False):
        with self._feed_lock:
            self._set_busy(True, "刷新最新资源")
            errors = []
            try:
                enabled = self.rt.enabled_sources()
                if not enabled:
                    errors.append("没有启用的资源源")
                for source in enabled:
                    self._set_busy(True, "刷新{}".format(SOURCE_INFO[source]["name"]))
                    try:
                        releases = fetch_releases(self.rt.sources, source)
                        count = 0
                        for release in releases:
                            release["feed_visible"] = True
                            try:
                                self.rt.db.upsert_release(release)
                                count += 1
                            except Exception as exc:
                                errors.append("{}: {}".format(source, truncate(str(exc), 120)))
                        self._set_source_status(source, True, count, "")
                        log.info("Feed %s: %s releases", source, count)
                    except Exception as exc:
                        message = str(exc) or exc.__class__.__name__
                        errors.append("{}: {}".format(SOURCE_INFO[source]["name"], truncate(message, 180)))
                        self._set_source_status(source, False, 0, message)
                        log.warning("Feed %s failed: %s", source, message)
                now = iso_now()
                with self._lock:
                    self._state["last_feed_run"] = now
                    if not errors:
                        self._state["last_feed_success"] = now
                    self._state["last_error"] = truncate("；".join(errors), 500) if errors else ""
                if errors:
                    log.warning("Feed refresh completed with errors: %s", "; ".join(errors))
            finally:
                self._set_busy(False)

    # ------------------------------------------------------------------ subscriptions
    def _scan_all(self, force_backfill=False, manual=False):
        self._set_busy(True, "检查订阅")
        try:
            subs = self.rt.db.list_active_subscriptions()
            errors = []
            for index, sub in enumerate(subs, 1):
                if self._stop_event.is_set():
                    break
                self._set_busy(True, "检查订阅 {}/{}《{}》".format(index, len(subs), truncate(sub["title"], 24)))
                try:
                    self._scan_subscription_inner(sub, force_backfill=force_backfill)
                except Exception as exc:
                    log.exception("Subscription #%s scan failed", sub.get("id"))
                    message = truncate(str(exc), 300)
                    errors.append("《{}》: {}".format(truncate(sub["title"], 30), message))
                    try:
                        self.rt.db.update_subscription(sub["id"], {"last_checked": iso_now(), "last_error": message})
                    except Exception:
                        pass
            now = iso_now()
            with self._lock:
                self._state["last_sub_run"] = now
                if not errors:
                    self._state["last_sub_success"] = now
                self._state["last_error"] = truncate("；".join(errors), 500) if errors else ""
        finally:
            self._set_busy(False)

    def scan_subscription(self, sub_id, force_backfill=False):
        sub = self.rt.db.get_subscription(sub_id)
        if not sub or not sub.get("active"):
            return
        self._set_busy(True, "检查《{}》".format(truncate(sub["title"], 24)))
        try:
            self._scan_subscription_inner(sub, force_backfill=force_backfill)
            now = iso_now()
            with self._lock:
                self._state["last_sub_run"] = now
                self._state["last_sub_success"] = now
                self._state["last_error"] = ""
        except Exception as exc:
            log.exception("Subscription #%s scan failed", sub_id)
            try:
                self.rt.db.update_subscription(sub_id, {"last_checked": iso_now(), "last_error": truncate(str(exc), 300)})
            except Exception:
                pass
            raise
        finally:
            self._set_busy(False)

    def _fetch_for_subscription(self, sub, enabled_sources, fetch_errors):
        """Collect de-duplicated release rows relevant to a subscription."""
        source = self.rt.sources
        sub_id = sub["id"]
        title = sub["title"]
        linked_mikan = bool(sub.get("mikan_id"))
        keywords = keywords_for(sub)
        queries = []
        seen_queries = set()
        for keyword in keywords:
            if keyword and keyword.casefold() not in seen_queries:
                seen_queries.add(keyword.casefold())
                queries.append(keyword)
        queries = queries[:4]

        available_sources = [
            source_name for source_name in (sub.get("sources") or [])
            if source_name in enabled_sources and source_name in SOURCE_INFO
        ]
        if not available_sources:
            fetch_errors.append("没有可用的资源源：请检查全局资源源设置和这个订阅的来源")
            return []

        candidates = {}

        def add_release(release, relevant):
            if not relevant:
                return
            try:
                release["feed_visible"] = False
                release_id = self.rt.db.upsert_release(release)
            except Exception as exc:
                fetch_errors.append("保存资源失败: {}".format(truncate(str(exc), 120)))
                return
            if release_id and release_id not in candidates:
                stored = self.rt.db.get_release(release_id)
                if stored:
                    candidates[release_id] = stored

        for source_name in sub.get("sources") or []:
            if source_name not in enabled_sources or source_name not in SOURCE_INFO:
                continue
            self._set_busy(True, "检查《{}》· {}".format(truncate(title, 18), SOURCE_INFO[source_name]["short"]))
            if source_name == "mikan" and linked_mikan:
                try:
                    releases = fetch_releases(
                        source, "mikan", mikan_id=sub.get("mikan_id"), mikan_title=title
                    )
                    for release in releases:
                        add_release(release, True)
                    self._set_source_status("mikan", True, len(releases), "")
                except Exception as exc:
                    message = str(exc) or exc.__class__.__name__
                    fetch_errors.append("{}: {}".format(SOURCE_INFO[source_name]["name"], truncate(message, 180)))
                    self._set_source_status(source_name, False, 0, message)
                continue

            if not queries:
                fetch_errors.append("《{}》没有可用的搜索关键词".format(truncate(title, 24)))
                continue
            source_had_error = None
            for query in queries:
                try:
                    releases = fetch_releases(source, source_name, query=query)
                    relevant_count = 0
                    for release in releases:
                        if not _title_contains_any(release.get("title", ""), keywords):
                            continue
                        relevant_count += 1
                        add_release(release, True)
                    self._set_source_status(source_name, True, len(releases), "")
                    log.debug("Query %s '%s' -> %s releases, %s relevant", source_name, query, len(releases), relevant_count)
                except Exception as exc:
                    source_had_error = str(exc) or exc.__class__.__name__
                    fetch_errors.append("{}: {}".format(SOURCE_INFO[source_name]["name"], truncate(source_had_error, 180)))
                    self._set_source_status(source_name, False, 0, source_had_error)
                    break
            if source_had_error:
                log.warning("Source %s failed for subscription #%s: %s", source_name, sub_id, source_had_error)
        return list(candidates.values())

    def _scan_subscription_inner(self, sub, force_backfill=False):
        sub_id = sub["id"]
        enabled_sources = self.rt.enabled_sources()
        fetch_errors = []
        candidates = self._fetch_for_subscription(sub, enabled_sources, fetch_errors)
        had_success = not fetch_errors
        initial_scan = not bool(sub.get("backfill_done"))
        is_backfill = bool(force_backfill or (initial_scan and sub.get("backfill")))

        allowed = set(sub.get("sources") or []) & set(enabled_sources)
        candidates = [release for release in candidates if release.get("source") in allowed]
        # Keep every fetched release in the subscription's catalog, even ones outside
        # the filter or older than the auto-download cutoff. The episode list reads
        # from this catalog so users can browse and manually send any version.
        try:
            self.rt.db.record_catalog_releases(sub_id, [release["id"] for release in candidates])
        except Exception as exc:
            log.warning("Could not update catalog for subscription #%s: %s", sub_id, exc)
        if initial_scan and not is_backfill:
            created_at = parse_iso(sub.get("created_at"))
            for release in list(candidates):
                pub = parse_iso(release.get("pub_date")) or parse_iso(release.get("fetched_at"))
                if created_at and pub and pub < created_at:
                    candidates.remove(release)

        max_backfill = self.rt.int_setting("max_backfill_episodes")
        auto_globally = self.rt.bool_setting("auto_download")
        auto_for_sub = bool(sub.get("auto_download")) and auto_globally
        used_groups = set(self.rt.db.subscription_used_groups(sub_id))
        submitted = 0
        new_matches = 0
        send_errors = []
        now = iso_now()
        last_match = None

        def linked_release(release):
            return bool(
                sub.get("mikan_id")
                and release.get("source") == "mikan"
                and str(release.get("mikan_id") or "") == str(sub.get("mikan_id") or "")
            )

        matching = []
        for release in candidates:
            if release_matches(sub, release, linked=linked_release(release)):
                matching.append(release)

        if sub.get("one_per_episode"):
            groups = {}
            for release in matching:
                key = build_episode_key(
                    release.get("title", ""),
                    release.get("episode"),
                    bool(release.get("is_batch")),
                )
                groups.setdefault(key, []).append(release)
            entries = []
            for key, releases in groups.items():
                if self.rt.db.episode_claimed(sub_id, key):
                    continue
                newest = max((parse_iso(r.get("pub_date")) or parse_iso(r.get("fetched_at")) for r in releases),
                             default=None)
                entries.append((key, releases, newest))
            entries.sort(key=lambda item: item[2] or parse_iso("1970-01-01T00:00:00Z"))
            if is_backfill:
                entries = entries[-max_backfill:]
            for key, releases, _ in entries:
                if self.rt.db.episode_claimed(sub_id, key):
                    continue
                selected = max(releases, key=lambda rel: rank_release(sub, rel, used_groups))
                is_new = self.rt.db.record_subscription_release(sub_id, selected["id"], downloaded=False)
                if is_new:
                    new_matches += 1
                    last_match = now
                if auto_for_sub:
                    try:
                        task, _created = self.rt.sender.submit(selected["id"], sub_id, retry_failed=False)
                        if task:
                            self.rt.db.claim_episode(sub_id, key, selected.get("episode"), selected["id"])
                            self.rt.db.mark_subscription_release_downloaded(sub_id, selected["id"])
                            if _created:
                                submitted += 1
                            if selected.get("subgroup"):
                                used_groups.add(selected["subgroup"].casefold())
                    except Exception as exc:
                        send_errors.append("《{}》发送到下载客户端失败: {}".format(truncate(sub["title"], 24), truncate(str(exc), 120)))
                        log.warning("Could not send %s for subscription #%s: %s", selected.get("title"), sub_id, exc)
        else:
            already = []
            for release in matching:
                if self.rt.db.subscription_release_downloaded(sub_id, release["id"]):
                    continue
                already.append(release)
            already.sort(key=lambda r: parse_iso(r.get("pub_date")) or parse_iso(r.get("fetched_at")) or utcnow())
            if is_backfill:
                already = already[-max_backfill:]
            for release in already:
                is_new = self.rt.db.record_subscription_release(sub_id, release["id"], downloaded=False)
                if is_new:
                    new_matches += 1
                    last_match = now
                if auto_for_sub:
                    try:
                        task, _created = self.rt.sender.submit(release["id"], sub_id, retry_failed=False)
                        if task:
                            self.rt.db.mark_subscription_release_downloaded(sub_id, release["id"])
                            if _created:
                                submitted += 1
                            if release.get("subgroup"):
                                used_groups.add(release["subgroup"].casefold())
                    except Exception as exc:
                        send_errors.append("《{}》发送到下载客户端失败: {}".format(truncate(sub["title"], 24), truncate(str(exc), 120)))
                        log.warning("Could not send %s for subscription #%s: %s", release.get("title"), sub_id, exc)

        errors = fetch_errors + send_errors
        update = {"last_checked": now, "last_error": truncate("；".join(errors), 600) if errors else ""}
        if last_match:
            update["last_match_at"] = last_match
        if initial_scan:
            if is_backfill and fetch_errors and not had_success:
                # Retry the full backfill next cycle; already-claimed episodes are skipped.
                pass
            else:
                update["backfill_done"] = 1
        self.rt.db.update_subscription(sub_id, update)
        log.info(
            "Subscription #%s '%s': candidates=%s matching=%s new=%s submitted=%s errors=%s backfill=%s",
            sub_id, sub.get("title"), len(candidates), len(matching), new_matches, submitted,
            len(errors), is_backfill,
        )
        return {"matched": len(matching), "new": new_matches, "submitted": submitted, "errors": errors}


def _title_contains_any(title, keywords):
    title_cf = (title or "").casefold()
    for keyword in keywords or []:
        if keyword and keyword.casefold() in title_cf:
            return True
    return False
