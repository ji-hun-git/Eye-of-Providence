# <img src="anbu/web/icon.svg" width="36" alt=""> Eye of Providence (섭리의 눈)

**English** | [한국어](README.ko.md)

**Is everyone you care about safe right now?**

Add the places where your family and friends are. Eye of Providence checks official warnings, earthquakes, cyclones and floods, fires and fine dust. When something is wrong it says why, says what to do, and has a message ready so you can check in.

The Eye of Providence is the symbol of an eye that sees everything. This one **tells you when it could not see.** The command is `anbu`, the Korean word for asking after someone.

![Eye of Providence demo: Gangneung is marked Act now for a heavy snow warning, Buffalo is on Watch for wind, and Mokpo could not be fully checked because the KMA did not answer](docs/screen-en.jpg)

<sub>Made-up data. See it with `anbu serve --demo`.</sub>

## The one rule

> **"Could not check" is never shown as "safe".**

When a hazard map fails to load its data it looks empty, and an empty map looks just like a quiet day. Eye of Providence says "No known danger" only when every source has answered. If one is silent, unreadable or missing for that country, the place gets a hatched mark and a plain sentence about what was not checked. If a source drops out briefly, its last answer stands in for 1 to 6 hours, depending on the source, and is marked "Older answer".

## Start

You need Python 3.11 or newer. No API keys, no other packages.

```bash
git clone https://github.com/ji-hun-git/Eye-of-Providence
cd Eye-of-Providence
pip install .
anbu serve --open
```

Or from the command line:

```bash
anbu add "Mum" "Buffalo"
anbu check
```

### Alerts on your phone

```bash
anbu notify on      # then subscribe in the ntfy app
anbu notify test
anbu watch          # checks every 10 minutes
```

You get a message when a danger appears or grows, when it is over, and when a source has been silent for an hour. The computer must be on, with `anbu watch` running.

## What it checks

| Source | Where | What |
|---|---|---|
| Korea Meteorological Administration | Korea | Warnings, matched to your district with the KMA's own zone table |
| National Weather Service | United States | Every alert for the point |
| KMA earthquakes | Korea | Shaking measured in each district |
| JMA | Japan | Warnings and measured shaking by municipality, tsunami |
| MeteoAlarm | 39 countries, mostly in Europe | Official warnings from each national service |
| USGS | World | Estimated shaking from earthquakes |
| GDACS | World | Cyclones, floods, volcanoes, tsunamis |
| NASA FIRMS | World | Heat seen by satellite within 10 km |
| Open-Meteo | World | Estimated fine dust (PM2.5) |

## Evidence

**Missed warnings.** On 23 December 2026, 19 of 30 US cities had 28 alerts between them. None of the 28 had a polygon, so a map that only draws polygons shows none of them. anbu asks by point and gets them all.

**Small earthquakes in Korea.** On 22 December 2026 a magnitude 3.6 struck Seocheon and was measured at intensity 5. Nineteen hours later it was still not in the USGS list. For Korea and Japan anbu therefore uses the shaking measured in each district by the national service. Only in the minutes before that is published does it estimate, and it says so.

**Korean warning texts.** Checked against all 381 warnings and advance notices the KMA page listed from 24 November to 24 December 2026. All 160 different area texts that include land could be read. This turned up a province name, changed in July, that had not been understood; it is fixed.

**A frozen file.** The JMA warnings file that most tools use still answers normally, but its contents stopped on 28 May 2026. anbu reads the new one, and reports "could not check" if that goes 24 hours without an update.

**Estimated shaking elsewhere.** Compared with the shaking people reported to USGS *Did You Feel It?* The thresholds were set on earthquakes from 2023 to June 2025. This is the result on 44 later ones, 2,513 map cells:

| Rule | Caught, of cells reporting intensity 4+ | Right when it speaks |
|---|---:|---:|
| **anbu (estimated intensity 3.5+)** | **87%** | **73%** |
| within 100 km | 72% | 30% |
| within 200 km | 89% | 22% |

On the earthquakes used to set the thresholds it was 65% and 63%. Estimates run slightly low, and lower still beyond 500 km. Reproduce with `python tools/validate_quakes.py`.

**Tests.** `python -m unittest discover -s tests -t .` They also check that every KMA warning zone reaches at least one district.

## Limits

- **It does not replace official emergency alerts.** In an emergency, call your local emergency number.
- Outside Korea, the United States, Japan and the 39 MeteoAlarm countries it cannot read local official warnings yet, so it never says "No known danger" there.
- A tsunami warning in Japan is shown for "part of the coast", without telling which. River flood forecasts there are not read yet.
- European warnings cover today and tomorrow only. The German list is large and can take 10 to 20 seconds; until then it is shown as loading.
- When a European list is empty, anbu cannot tell a quiet day from a country that has stopped sending.
- Outside Korea, Japan and the United States, small earthquakes (roughly below magnitude 4.5) can be missing.
- The KMA earthquake list starts over on 1 January. For that day anbu says it could not check, because the night before is not in it.
- Korean warnings are read from the KMA's public page. If the page changes, anbu says it could not check.
- Satellite heat may be a factory rather than a wildfire, so it never goes above Watch.
- A warning for part of a district, such as its mountains, is marked as covering only part.

## Privacy

Your places stay in `~/.anbu`, and the page opens only on your computer. This is all that leaves it:

- Coordinates of US places, to about 1 km (National Weather Service)
- The municipality of places in Japan (JMA) and the country of places in Europe (MeteoAlarm)
- Coordinates of every place, to about 10 km (Open-Meteo)
- What you type when looking for a city outside Korea (Open-Meteo)
- If phone alerts are on, their text: name, place and danger. They pass through the ntfy server, and anyone who knows the topic can read them. Use `--server` for your own.

## Sources and terms

KMA, JMA, [MeteoAlarm](https://meteoalarm.org) (warnings under terms equivalent to CC BY 4.0; region outlines state no licence, so they are not included: anbu fetches them from the [public file](https://gitlab.com/meteoalarm-pm-group/documents) the first time you check a European place and keeps them on your computer), National Weather Service, USGS, GDACS, NASA FIRMS, [Open-Meteo](https://open-meteo.com) (CC BY 4.0; the free API is for non-commercial use) and [GeoNames](https://www.geonames.org) (CC BY 4.0). Shaking follows Atkinson & Wald (2007), *Seismological Research Letters* 78(3).

Code under the [MIT License](LICENSE).
