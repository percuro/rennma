import Toybox.Application;
import Toybox.Application.Storage;
import Toybox.Background;
import Toybox.Lang;
import Toybox.System;
import Toybox.Time;

// Opened, the app fetches the workouts of the next seven days and lists them; choosing one starts
// it. Closed, it looks every three hours whether something has changed and offers to load it: files
// can only be fetched while the app is open.
(:background)
class RennmaApp extends Application.AppBase {
    function initialize() {
        AppBase.initialize();
    }

    function getInitialView() {
        Background.registerForTemporalEvent(new Time.Duration(3 * 3600));
        var view = new SyncView();
        return [view, new SyncDelegate(view)];
    }

    function getServiceDelegate() {
        return [new ChangeWatcher()];
    }
}

(:background)
class ChangeWatcher extends System.ServiceDelegate {
    function initialize() {
        ServiceDelegate.initialize();
    }

    function onTemporalEvent() {
        Feed.fetch(method(:onFeed));
    }

    function onFeed(code, data) {
        var feed = Feed.read(code, data);
        if (feed != null) {
            var mark = feed["h"];
            // Asked once for each change, not again after a "no"
            if (!mark.equals(Storage.getValue("loaded")) && !mark.equals(Storage.getValue("asked"))) {
                Storage.setValue("asked", mark);
                Background.requestApplicationWake("Neue Einheiten von rennma laden?");
            }
        }
        Background.exit(null);
    }
}
