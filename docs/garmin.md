# Garmin

rennma reads a person's own activities through Garmin's [Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api). Everybody enters their own key in the profile and sees only their own training. Nothing is ever written to Garmin.

## The key

1. In Garmin Connect on the web, create a personal API key in the settings. Garmin shows it once and lets you choose how long it is valid (30, 90, 180 or 365 days).
2. In rennma, open *Profile → Garmin*, paste the key and say how long it is valid; the day it ends follows from that and can be changed. Garmin is asked at once whether it takes the key; a wrong one is not stored.
3. The import starts within seconds: first the last days, then everything older.

Garmin does not tell an app when a key ends, so the date you enter is all rennma has to go by. It warns 14 days before, on *Today*, *History* and in the profile; *Change the end date* corrects a mistake. Once the key has ended, or Garmin refuses it, nothing new arrives until you enter another one. What is here stays.

The key is stored encrypted with `SECRETS_KEY`, and so is the token of a day it is exchanged for. Neither ever goes to a browser, into a log or into *My data*; only the last four characters are shown. Removing the key keeps the activities; deleting the account deletes both.

Garmin's program is for private, non-commercial use of your own data, and you are responsible for keeping it safe ([Garmin's FAQ](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)). Garmin's terms of use contain *Supplemental Terms for Personal API Access*: read them before you create a key.

## What is read, and when

| When | What |
|---|---|
| Every two hours, and with *Sync now* | All activities of the last 14 days, as a whole: new ones are added, changed ones updated, and one that Garmin has left out twice in a row is removed |
| With the same request, every time | Nights and days: sleep, HRV, resting heart rate and Body Battery of the last seven days; four weeks the first time. Once a day the heart rate zones |
| Once, after the first key | Everything older, a hundred activities at a time, from the newest back to the first. It goes on where it stopped after a restart or a failure |

- At most one request leaves per second; nobody else's import runs at the same time.
- *Sync now* asks again after ten seconds at the earliest.
- If Garmin does not answer, the next attempt follows after ten minutes; if it asks to be left alone, after half an hour or as long as it says. The page says why there is nothing new.
- **An activity older than 14 days that you change or delete at Garmin stays here as it was.**

## What is stored

For each activity: Garmin's number and kind, start (local and UTC), duration, moving time, distance, climb, average and highest heart rate, seconds in the five heart rate zones, training load, average and normalized power, sets and repetitions.

For each day: the time asleep and Garmin's sleep score, the mean HRV of the night and whether Garmin is still learning, the resting heart rate, and the lowest, highest and latest Body Battery. For the person: the floors of the five heart rate zones, the highest heart rate and the one at the lactate threshold; they are deleted with the key.

**Not stored:** where an activity started, its title (Garmin usually puts the place into it) and Garmin's answer itself. Activities are therefore called by their kind (*Running*, *Indoor cycling*).

What Garmin has no value for stays empty, and the page of the activity says so. Older activities usually have no zones and no power. A 0 from Garmin counts as "no value".

Laps and the course of the heart rate are only in the original file (FIT), which rennma does not read yet.

## Where the nights and days come from

| Address below Garmin's API | Read from it |
|---|---|
| `/usersummary-service/v2/dailysummaries?startDate=…&endDate=…` | `data[]`: `heartRate.restingValue`, `bodyBattery.minValue`, `.maxValue`, `.latestValue` |
| `/sleep-service/sleep/dailySleepSummariesByDate?startDate=…&endDate=…` | `sleepTimeSeconds`, `sleepScores.overall.value` |
| `/hrv-service/hrv/daily/<from>/<to>` | `hrvSummaries[]`: `lastNightAvg`; `status` `NONE` or a `feedbackPhrase` with `ONBOARDING` = still learning |
| `/biometric-service/heartRateZones/v2` | the entry with `sport` `DEFAULT`: `zone1Floor` to `zone5Floor`, `maxHeartRateUsed`, `lactateThresholdHeartRateUsed` |

Each entry carries `calendarDate`; a night belongs to the day it ends on. The names were recorded with the probe (`spike/garmin_probe.py`); **the app itself has only read them from a stand-in so far**, see [Manual checks](manual-checks.md). If one of these addresses fails or answers differently, its values are missing and the log says which; the activities do not depend on it.

A watch without HRV or Body Battery leaves the tile with *no data*. The readiness of the day rests on the own impression and the HRV against the own range only (at least 14 nights of the last 28). It is a suggestion for training, not a medical statement.

## Groups of sports

The charts have four colours and a hatching, always for the same group:

| Group | Garmin's kinds |
|---|---|
| Swimming | everything under *swimming* |
| Cycling | everything under *cycling*, also indoors |
| Running | everything under *running*, also trail and treadmill, and cross-country skiing |
| Strength | strength training |
| Other | everything else, e.g. bouldering, hiking, yoga |

The mapping is in `backend/app/services/activity_groups.py`, the names of the kinds in `frontend/src/i18n/`.

## When something is wrong

| Message | Meaning |
|---|---|
| Garmin no longer accepts your key | It ended, was deleted at Garmin or replaced. Enter a new one |
| Your Garmin key can no longer be read here | `SECRETS_KEY` is another one than when the key was entered. Enter the key again |
| Garmin is not answering right now | Garmin or the way to it is down. The next attempt comes by itself |
| Garmin gave an unexpected answer | The Personal API may have changed. The log names the connection (its number, not the person) |
