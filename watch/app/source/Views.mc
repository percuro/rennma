import Toybox.Graphics;
import Toybox.Lang;
import Toybox.System;
import Toybox.WatchUi;

const ICE = 0xAAFFFF;

// While loading: what is happening. When done it gives way to the list.
class SyncView extends WatchUi.View {
    var sync = new Sync();
    private var _started = false;

    function initialize() {
        View.initialize();
    }

    function onShow() {
        if (!_started) {
            _started = true;
            sync.start();
        }
    }

    function onUpdate(dc) {
        var x = dc.getWidth() / 2;
        var y = dc.getHeight() / 2;
        var middle = Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER;
        dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_BLACK);
        dc.clear();
        dc.drawText(x, y, Graphics.FONT_SMALL, sync.status, middle);
        dc.setColor(ICE, Graphics.COLOR_TRANSPARENT);
        dc.drawText(x, y - 50, Graphics.FONT_TINY, "rennma", middle);
        if (sync.done && sync.feed != null) {
            WatchUi.switchToView(sessionMenu(sync), new SessionDelegate(sync), WatchUi.SLIDE_IMMEDIATE);
        } else if (sync.done) {
            dc.drawText(x, y + 50, Graphics.FONT_XTINY, "START: noch einmal", middle);
        }
    }
}

class SyncDelegate extends WatchUi.BehaviorDelegate {
    private var _view;

    function initialize(view) {
        BehaviorDelegate.initialize();
        _view = view;
    }

    function onSelect() {
        if (_view.sync.done) {
            _view.sync.start();
        }
        return true;
    }
}

function sessionMenu(sync) {
    var menu = new WatchUi.Menu2({ :title => sync.status });
    var sessions = sync.feed["s"];
    for (var i = 0; i < sessions.size(); i++) {
        var s = sessions[i];
        var below = s["w"] + "  " + Feed.hours(s["m"]);
        if (s["f"] && sync.workout(s["i"]) == null) {
            below = s["w"] + "  fehlt";
        }
        menu.addItem(new WatchUi.MenuItem(s["t"], below, s["i"], null));
    }
    if (sessions.size() == 0) {
        menu.addItem(new WatchUi.MenuItem("Nichts geplant", null, "", null));
    }
    return menu;
}

class SessionDelegate extends WatchUi.Menu2InputDelegate {
    private var _sync;

    function initialize(sync) {
        Menu2InputDelegate.initialize();
        _sync = sync;
    }

    // The watch asks for confirmation and opens its own workout player
    function onSelect(item) {
        var workout = _sync.workout(item.getId());
        if (workout != null) {
            System.exitTo(workout.toIntent());
        }
    }
}
