import Toybox.Application;
import Toybox.Application.Storage;
import Toybox.Background;
import Toybox.Lang;
import Toybox.System;
import Toybox.Time;
import Toybox.WatchUi;

(:background)
class FaceApp extends Application.AppBase {
    function initialize() {
        AppBase.initialize();
    }

    function getInitialView() {
        // The first look right away, or as soon as five minutes have passed since the last one
        if (Background.getTemporalEventRegisteredTime() == null) {
            Background.registerForTemporalEvent(new Time.Duration(30 * 60));
        }
        return [new FaceView()];
    }

    function getServiceDelegate() {
        return [new FeedKeeper()];
    }

    function onBackgroundData(data) {
        WatchUi.requestUpdate();
    }

    function onSettingsChanged() {
        WatchUi.requestUpdate();
    }
}

// Every half hour: keep the plan at hand, so the face also shows it without the phone
(:background)
class FeedKeeper extends System.ServiceDelegate {
    function initialize() {
        ServiceDelegate.initialize();
    }

    function onTemporalEvent() {
        Feed.fetch(method(:onFeed));
    }

    function onFeed(code, data) {
        var feed = Feed.read(code, data);
        if (feed != null) {
            Storage.setValue("feed", feed);
        }
        Background.exit(feed != null);
    }
}
