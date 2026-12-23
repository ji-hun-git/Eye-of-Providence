# anbu (안부)

**English** | [한국어](README.ko.md)

**Is everyone you care about safe right now?**

Add the places where your family and friends are. anbu checks official warnings, earthquakes, cyclones and floods, fires and fine dust. When something is wrong it says why, says what to do, and has a message ready so you can check in. *Anbu* is the Korean word for asking after someone.

![anbu demo: Gangneung is marked Act now for a heavy snow warning, Buffalo is on Watch for wind, and Mokpo could not be fully checked because the KMA did not answer](docs/screen-en.jpg)

<sub>Made-up data. See it with `anbu serve --demo`.</sub>

## The one rule

> **"Could not check" is never shown as "safe".**

When a hazard map fails to load its data it looks empty, and an empty map looks just like a quiet day. anbu says "No known danger" only when every source has answered. If one is silent, unreadable or missing for that country, the place gets a hatched mark and a plain sentence about what was not checked. If a source drops out briefly, its last answer stands in for 1 to 6 hours, depending on the source, and is marked "Older answer".

## Start

You need Python 3.11 or newer. No API keys, no other packages.

```bash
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
| USGS | World | Estimated shaking from earthquakes |
| GDACS | World | Cyclones, floods, volcanoes, tsunamis |
| NASA FIRMS | World | Heat seen by satellite within 10 km |
| Open-Meteo | World | Estimated fine dust (PM2.5) |

## Evidence

**Missed warnings.** On 23 December 2026, 19 of 30 US cities had 28 alerts between them. None of the 28 had a polygon, so a map that only draws polygons shows none of them. anbu asks by point and gets them all.

**Earthquakes.** Compared with the shaking people reported to USGS *Did You Feel It?* The thresholds were set on earthquakes from 2023 to June 2025. This is the result on 44 later ones, 2,513 map cells:

| Rule | Caught, of cells reporting intensity 4+ | Right when it speaks |
|---|---:|---:|
| **anbu (estimated intensity 3.5+)** | **87%** | **73%** |
| within 100 km | 72% | 30% |
| within 200 km | 89% | 22% |

On the earthquakes used to set the thresholds it was 65% and 63%. Estimates run slightly low, and lower still beyond 500 km. Reproduce with `python tools/validate_quakes.py`.

**Tests.** `python -m unittest discover -s tests -t .` They also check that every KMA warning zone reaches at least one district.

## Limits

- **It does not replace official emergency alerts.** In an emergency, call your local emergency number.
- Outside Korea and the United States it cannot read local official warnings yet, so it never says "No known danger" there.
- The USGS feed can miss small earthquakes outside the US (roughly below magnitude 4.5).
- Korean warnings are read from the KMA's public page. If the page changes, anbu says it could not check.
- Satellite heat may be a factory rather than a wildfire, so it never goes above Watch.
- A warning for part of a district, such as its mountains, is marked as covering only part.

## Privacy

Your places stay in `~/.anbu`, and the page opens only on your computer. This is all that leaves it:

- Coordinates of US places, to about 1 km (National Weather Service)
- Coordinates of every place, to about 10 km (Open-Meteo)
- What you type when looking for a city outside Korea (Open-Meteo)
- If phone alerts are on, their text: name, place and danger. They pass through the ntfy server, and anyone who knows the topic can read them. Use `--server` for your own.

## Sources and terms

KMA, National Weather Service, USGS, GDACS, NASA FIRMS, [Open-Meteo](https://open-meteo.com) (CC BY 4.0; the free API is for non-commercial use) and [GeoNames](https://www.geonames.org) (CC BY 4.0). Shaking follows Atkinson & Wald (2007), *Seismological Research Letters* 78(3).

Code under the [MIT License](LICENSE).
