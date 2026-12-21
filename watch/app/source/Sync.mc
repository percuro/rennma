import Toybox.Application.Storage;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.PersistedContent;
import Toybox.WatchUi;

// Fetches the feed, then one file after the other, and takes away what is no longer planned.
//
// Storage "files": session id → [mark of its content, id of the workout on the watch].
class Sync {
    var status = "Verbinde …";
    var done = false;
    var failed = 0;
    var feed = null;

    private var _todo = [];
    private var _total = 0;
    private var _files = {};

    function initialize() {
    }

    function start() {
        done = false;
        failed = 0;
        _files = Storage.getValue("files");
        if (_files == null) {
            _files = {};
        }
        Feed.fetch(method(:onFeed));
    }

    function onFeed(code, data) {
        feed = Feed.read(code, data);
        if (feed == null) {
            // Without a connection the last plan is still good
            feed = Storage.getValue("feed");
            finish(feed == null ? explain(code) : "Letzter Stand");
            return;
        }
        Storage.setValue("feed", feed);
        tidy();
        _todo = [];
        var sessions = feed["s"];
        for (var i = 0; i < sessions.size(); i++) {
            if (sessions[i]["f"] && !_files.hasKey(sessions[i]["i"])) {
                _todo.add(sessions[i]);
            }
        }
        _total = _todo.size();
        next();
    }

    function onFile(code, data) {
        var session = _todo[0];
        _todo = _todo.slice(1, null);
        // A refused file can come back as 200 with nothing in it
        var workout = (code == 200 && data != null) ? data.next() : null;
        if (workout == null) {
            failed++;
        } else {
            _files[session["i"]] = [session["c"], workout.getId()];
            Storage.setValue("files", _files);
        }
        next();
    }

    // The workout on the watch for a session, or null
    function workout(id) {
        var entry = _files[id];
        if (entry == null) {
            return null;
        }
        var all = PersistedContent.getAppWorkouts();
        for (var w = all.next(); w != null; w = all.next()) {
            if (w.getId() == entry[1]) {
                return w;
            }
        }
        return null;
    }

    private function next() {
        if (_todo.size() == 0) {
            if (failed == 0) {
                Storage.setValue("loaded", feed["h"]);
            }
            finish(failed == 0 ? "Bereit" : failed + " nicht geladen");
            return;
        }
        status = Lang.format("Lade $1$ von $2$", [_total - _todo.size() + 1, _total]);
        WatchUi.requestUpdate();
        Feed.request(
            "/api/watch/workout/" + _todo[0]["i"] + ".fit",
            Communications.HTTP_RESPONSE_CONTENT_TYPE_FIT,
            method(:onFile)
        );
    }

    // Forget files that are gone from the plan, changed, or deleted on the watch, and remove the rest of them
    private function tidy() {
        var marks = {};
        var sessions = feed["s"];
        for (var i = 0; i < sessions.size(); i++) {
            marks[sessions[i]["i"]] = sessions[i]["c"];
        }
        var wanted = {};
        var ids = _files.keys();
        for (var i = 0; i < ids.size(); i++) {
            var entry = _files[ids[i]];
            if (entry[0].equals(marks[ids[i]])) {
                wanted[entry[1]] = ids[i];
            }
        }
        var extra = [];
        var kept = {};
        var all = PersistedContent.getAppWorkouts();
        for (var w = all.next(); w != null; w = all.next()) {
            var id = wanted[w.getId()];
            if (id == null) {
                extra.add(w);
            } else {
                kept[id] = _files[id];
            }
        }
        for (var i = 0; i < extra.size(); i++) {
            extra[i].remove();
        }
        _files = kept;
        Storage.setValue("files", _files);
    }

    private function finish(text) {
        status = text;
        done = true;
        WatchUi.requestUpdate();
    }

    private function explain(code) {
        if (code == 401 || code == 403) {
            return "Schlüssel falsch";
        }
        if (code == Communications.BLE_CONNECTION_UNAVAILABLE) {
            return "Handy nicht verbunden";
        }
        if (code == Communications.SECURE_CONNECTION_REQUIRED) {
            return "Adresse braucht https";
        }
        return "Keine Antwort (" + code + ")";
    }
}
