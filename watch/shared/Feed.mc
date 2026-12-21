import Toybox.Application.Properties;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.Time;

// What both programs share: asking rennma for the feed. The shape of the feed is described in
// backend/app/services/planning/watch.py.
(:background)
module Feed {
    const VERSION = 1;

    function fetch(callback) {
        request("/api/watch/feed", Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON, callback);
    }

    function request(path, type, callback) {
        var key = Properties.getValue("key");
        Communications.makeWebRequest(
            Properties.getValue("server") + path,
            null,
            {
                :method => Communications.HTTP_REQUEST_METHOD_GET,
                :headers => { "Authorization" => "Bearer " + key },
                :responseType => type
            },
            callback
        );
    }

    // The feed if the answer is one, else null
    function read(code, data) {
        if (code == 200 && data instanceof Dictionary && VERSION.equals(data["v"])) {
            return data;
        }
        return null;
    }

    // "2026-12-21" in the watch's own time zone
    function iso(moment) {
        var d = Time.Gregorian.info(moment, Time.FORMAT_SHORT);
        return Lang.format("$1$-$2$-$3$", [d.year.format("%04d"), d.month.format("%02d"), d.day.format("%02d")]);
    }

    // 100 → "1:40 h"
    function hours(minutes) {
        return Lang.format("$1$:$2$ h", [minutes / 60, (minutes % 60).format("%02d")]);
    }
}
