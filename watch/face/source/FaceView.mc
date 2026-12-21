import Toybox.Activity;
import Toybox.ActivityMonitor;
import Toybox.Application.Storage;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.Math;
import Toybox.System;
import Toybox.Time;
import Toybox.WatchUi;
import Toybox.Weather;

// Layout I in typeface 3 and colours C (watch/entwurf): the large hour with the minutes level with its
// top, the training week as a ring that begins and ends at the date.
//
// All places are pixels of the Fenix 6 (260 × 260). Drawn once a minute, no seconds: that is what the
// battery likes best.
class FaceView extends WatchUi.WatchFace {
    const DONE = 0x00AAAA;
    const TODAY = 0xAAFFFF;
    const WHITE = 0xFFFFFF;
    const QUIET = 0xAAAAAA;
    const BLACK = 0x000000;
    const CLEAR = Graphics.COLOR_TRANSPARENT;
    const LEFT = Graphics.TEXT_JUSTIFY_LEFT;
    const CENTRE = Graphics.TEXT_JUSTIFY_CENTER;

    const MIDDLE = 130;
    // Where the date breaks the ring, in degrees clockwise from twelve
    const GAP_START = 49;
    const GAP_END = 69;
    const TOP = 80;
    const HOUR_X = 122;
    const MINUTE_X = 212;
    const RACE_X = 44;
    const WEEKDAYS = ["SO", "MO", "DI", "MI", "DO", "FR", "SA"];

    private var _hour;
    private var _minute;
    private var _text;
    private var _small;

    function initialize() {
        WatchFace.initialize();
    }

    function onLayout(dc) {
        _hour = WatchUi.loadResource(Rez.Fonts.Hour);
        _minute = WatchUi.loadResource(Rez.Fonts.Minute);
        _text = WatchUi.loadResource(Rez.Fonts.Text);
        _small = WatchUi.loadResource(Rez.Fonts.Small);
    }

    function onUpdate(dc) {
        dc.setColor(WHITE, BLACK);
        dc.clear();
        dc.setAntiAlias(true);

        var now = Time.now();
        var today = Time.Gregorian.info(now, Time.FORMAT_SHORT);
        var iso = Feed.iso(now);
        var feed = Storage.getValue("feed");

        clock(dc);
        date(dc, today);
        week(dc, feed, iso);
        sky(dc, now);
        race(dc, feed, iso);
        training(dc, feed, iso);
        body(dc);
    }

    // Text by the line it stands on, as in the drafts
    private function write(dc, x, line, font, text, colour, justify) {
        dc.setColor(colour, CLEAR);
        dc.drawText(x, line - Graphics.getFontAscent(font), font, text, justify);
    }

    private function clock(dc) {
        var time = System.getClockTime();
        var hour = time.hour.format("%02d");
        if (!System.getDeviceSettings().is24Hour) {
            hour = (time.hour % 12 == 0 ? 12 : time.hour % 12).toString();
        }
        write(dc, HOUR_X, TOP + 80, _hour, hour, WHITE, CENTRE);
        // The hatching: from the upper left to the lower right, below a diagonal
        dc.setColor(BLACK, CLEAR);
        dc.setPenWidth(1);
        dc.setClip(HOUR_X - 56, TOP - 2, 112, 86);
        for (var n = 0; n < 90; n += 6) {
            dc.drawLine(HOUR_X - 56, TOP - 2 + n, HOUR_X + 56, TOP + 110 + n);
        }
        dc.clearClip();
        write(dc, MINUTE_X, TOP + 36, _minute, time.min.format("%02d"), WHITE, CENTRE);
    }

    private function date(dc, today) {
        write(dc, MINUTE_X, TOP - 10, _small, WEEKDAYS[today.day_of_week - 1] + " " + today.day, WHITE, CENTRE);
        dc.setColor(DONE, CLEAR);
        dc.fillRectangle(MINUTE_X - 22, TOP - 5, 44, 2);
    }

    // Seven equal days, Monday first after the date: done thick, today light, planned thin, rest a dot
    private function week(dc, feed, iso) {
        var days = "ppppppp";
        var now = -1;
        if (feed != null) {
            var since = daysBetween(feed["week"]["m"], iso);
            if (since >= 0 && since < 7) {
                days = feed["week"]["d"];
                now = since;
            }
        }
        var span = (360.0 - GAP_END + GAP_START) / 7;
        for (var i = 0; i < 7; i++) {
            var day = days.substring(i, i + 1);
            var from = GAP_END + i * span;
            var colour = day.equals("x") ? DONE : (i == now ? TODAY : QUIET);
            dc.setColor(colour, CLEAR);
            if (day.equals("-")) {
                var angle = Math.toRadians(from + span / 2 - 90);
                dc.fillCircle(MIDDLE + 124 * Math.cos(angle), MIDDLE + 124 * Math.sin(angle), i == now ? 4 : 2);
            } else {
                dc.setPenWidth(day.equals("x") || i == now ? 9 : 2);
                // drawArc counts from three o'clock against the clock
                dc.drawArc(
                    MIDDLE, MIDDLE, 124, Graphics.ARC_CLOCKWISE,
                    (450 - Math.round(from + 2).toNumber()) % 360,
                    (450 - Math.round(from + span - 2).toNumber()) % 360
                );
            }
        }
    }

    // The temperature and what the sun does next
    private function sky(dc, now) {
        var conditions = Weather.getCurrentConditions();
        var place = null;
        if (conditions != null) {
            place = conditions.observationLocationPosition;
            var degrees = conditions.temperature;
            if (degrees != null) {
                if (System.getDeviceSettings().temperatureUnits == System.UNIT_STATUTE) {
                    degrees = Math.round(degrees * 1.8 + 32).toNumber();
                }
                write(dc, 96, 54, _small, (degrees < 0 ? "−" + (-degrees) : degrees) + "°", QUIET, CENTRE);
            }
        }
        if (place == null) {
            var last = Activity.getActivityInfo();
            place = last == null ? null : last.currentLocation;
        }
        if (place == null) {
            return;
        }
        var up = true;
        var next = Weather.getSunrise(place, now);
        if (next == null || next.lessThan(now)) {
            up = false;
            next = Weather.getSunset(place, now);
        }
        if (next == null || next.lessThan(now)) {
            up = true;
            next = Weather.getSunrise(place, now.add(new Time.Duration(86400)));
        }
        if (next == null) {
            return;
        }
        sun(dc, 127, 53, up);
        var at = Time.Gregorian.info(next, Time.FORMAT_SHORT);
        write(dc, 138, 54, _small, at.hour + ":" + at.min.format("%02d"), QUIET, LEFT);
    }

    // Days until the race, level with the foot of the hour. Four digits would run into the hour.
    private function race(dc, feed, iso) {
        if (feed == null || feed["goal"] == null) {
            return;
        }
        var days = daysBetween(iso, feed["goal"]["d"]);
        if (days < 0 || days > 999) {
            return;
        }
        flag(dc, RACE_X - 6, 115);
        if (days > 0) {
            write(dc, RACE_X, 146, _text, days.toString(), WHITE, CENTRE);
        }
        write(dc, RACE_X, 164, _small, days == 0 ? "heute" : (days == 1 ? "Tag" : "Tage"), QUIET, CENTRE);
    }

    private function training(dc, feed, iso) {
        // An old plan says nothing about today
        if (feed == null || daysBetween(feed["from"], iso) < 0 || daysBetween(iso, feed["until"]) <= 0) {
            return;
        }
        var text = null;
        var more = 0;
        var sessions = feed["s"];
        for (var i = 0; i < sessions.size(); i++) {
            if (iso.equals(sessions[i]["d"])) {
                if (text == null) {
                    text = sessions[i]["t"];
                } else {
                    more++;
                }
            }
        }
        if (text == null) {
            write(dc, MIDDLE, 194, _text, "Ruhetag", QUIET, CENTRE);
            return;
        }
        if (more > 0) {
            text += " +" + more;
        }
        var font = dc.getTextWidthInPixels(text, _text) <= 190 ? _text : _small;
        write(dc, MIDDLE, 194, font, text, WHITE, CENTRE);
    }

    private function body(dc) {
        var pulse = null;
        var activity = Activity.getActivityInfo();
        if (activity != null) {
            pulse = activity.currentHeartRate;
        }
        if (pulse == null) {
            var newest = ActivityMonitor.getHeartRateHistory(1, true).next();
            if (newest != null && newest.heartRate != ActivityMonitor.INVALID_HR_SAMPLE) {
                pulse = newest.heartRate;
            }
        }
        heart(dc, 84, 213);
        write(dc, 95, 221, _small, pulse == null ? "--" : pulse.toString(), WHITE, LEFT);

        var info = ActivityMonitor.getInfo();
        if (info.steps != null) {
            shoe(dc, 134, 212);
            // In the light colour once the goal of the day is reached
            var reached = info.stepGoal != null && info.stepGoal > 0 && info.steps >= info.stepGoal;
            write(dc, 147, 221, _small, thousands(info.steps), reached ? TODAY : WHITE, LEFT);
        }
    }

    // Whole days from one "2026-12-21" to another
    private function daysBetween(from, to) {
        return (utc(to) - utc(from)) / 86400;
    }

    // Gregorian.moment reads its values as UTC, so there is no summer time in the difference
    private function utc(iso) {
        return Time.Gregorian.moment({
            :year => iso.substring(0, 4).toNumber(),
            :month => iso.substring(5, 7).toNumber(),
            :day => iso.substring(8, 10).toNumber(),
            :hour => 0, :minute => 0, :second => 0
        }).value();
    }

    private function thousands(n) {
        return n < 1000 ? n.toString() : (n / 1000) + "." + (n % 1000).format("%03d");
    }

    private function sun(dc, x, y, up) {
        dc.setColor(QUIET, CLEAR);
        dc.setClip(x - 7, y - 6, 15, 6);
        dc.fillCircle(x, y, 6);
        dc.clearClip();
        var tip = up ? -5 : 5;
        dc.setPenWidth(2);
        dc.drawLine(x - 4, y - 11 - tip / 2, x, y - 11 + tip / 2);
        dc.drawLine(x, y - 11 + tip / 2, x + 4, y - 11 - tip / 2);
    }

    private function flag(dc, x, y) {
        dc.setColor(QUIET, CLEAR);
        dc.fillPolygon([[x, y - 8], [x + 13, y - 8], [x + 9, y - 4], [x + 13, y + 1], [x, y + 1]]);
        dc.fillRectangle(x, y - 8, 2, 16);
    }

    private function heart(dc, x, y) {
        dc.setColor(QUIET, CLEAR);
        dc.fillCircle(x - 3, y - 2, 4);
        dc.fillCircle(x + 3, y - 2, 4);
        dc.fillPolygon([[x - 7, y], [x + 7, y], [x, y + 7]]);
    }

    private function shoe(dc, x, y) {
        dc.setColor(QUIET, CLEAR);
        dc.fillPolygon([[x - 8, y - 5], [x - 3, y - 5], [x + 1, y], [x + 8, y + 2], [x + 8, y + 6], [x - 8, y + 6]]);
    }
}
