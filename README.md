# <img src="anbu/web/icon.svg" width="36" alt=""> Eye of Providence (섭리의 눈)

**English** | [한국어](README.ko.md)

**Is everyone you care about safe right now?**

Add the places where your family and friends are. Eye of Providence checks official warnings, earthquakes, cyclones and floods, fires and fine dust. See the world's hazards and your people together on a 3D globe with real terrain. When something is wrong it says why, says what to do, and has a message ready so you can check in.

The Eye of Providence is the symbol of an eye that sees everything. This one **tells you when it could not see.** The command is `anbu`, the Korean word for asking after someone.

![Eye of Providence demo: a 3D globe with earthquakes, fires and warnings, and the state of each person on the left](docs/screen-en.jpg)

![50 mm of rain an hour calculated on the real terrain of Gangneung: the valleys where water gathers, and its depth at the chosen spot](docs/flood-ko.jpg)

<sub>The people and their dangers are made up; the globe shows real data. See it with `anbu serve --demo`.</sub>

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

## The globe

- **Real terrain.** Mountains and sea floor are drawn from elevation data at true height. Point at a spot for its height or depth, or switch to "Elevation" to see it in colour.
- **Live data.** Earthquakes, cyclones, floods, volcanoes, fires, weather warnings, rain and snow. Each one says whether it was checked, is loading, or could not be checked, so an empty map never passes for a safe one.
- **Blind spots.** Countries whose official warnings cannot be read are hatched, so the map also shows what is not known.
- **Check anywhere.** Click any point on Earth and it is checked just like your own places. Within 5 km of a border it says that the neighbour's warnings were not checked.
- **Rain experiment.** Let rain fall on the real ground of a place and see where the water gathers.
- **Connections.** Open a place to fly there and see a line to whatever threatens it. Pick an earthquake to see how far it is from your people.
- **The last 24 hours.** Drag the time bar to replay earthquakes and fires.
- Night is dark where it is night now, from the real position of the sun.

Warning areas are drawn for Korea, the United States, Japan and the 39 MeteoAlarm countries. Korean zones come without outlines, so the towns inside are shown as dots. Japan is drawn by forecast area, which is wider than a municipality; a chosen place is checked by municipality.

## The rain experiment

Rain of 10 to 150 mm an hour falls for three hours on the real ground around a place, about 8 km across in Korea. The browser itself solves the two-dimensional shallow water equations (local inertial form), which move water by its pressure and the friction of the ground.

`node --test tests/flood.test.mjs` checks that:

- a still lake over uneven ground is unchanged after an hour, to a billionth of a metre;
- the rain that fell equals the water left plus the water that ran off;
- the depth under steady rain on a slope is within 5% of Manning's equation;
- a wave spreading over flat ground matches the exact solution (Hunter et al. 2005) to about 2 cm on average, for a wave 1.6 m deep. Its very front comes out too shallow.

It was also compared with real rivers. After three hours at 50 mm an hour, 84% (Gangneung) and 87% (Cheongju) of the streams in OpenStreetMap had more than 30 cm of water within 90 m, against 43% and 40% for land in general. Much water also stands away from any stream, partly in false hollows caused by errors in the height data.

**It is not a forecast or a flood map.** It leaves out water soaking into the ground, drains, banks, buildings and rivers arriving from beyond the map. Use your local authority's flood map to decide where to go. It has not been compared with records of real floods yet.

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

Places here include any spot you click on the map to check.

- Coordinates of US places, to about 1 km (National Weather Service)
- The municipality of places in Japan (JMA) and the country of places in Europe (MeteoAlarm)
- Coordinates of every place, to about 10 km (Open-Meteo)
- What you type when looking for a city outside Korea (Open-Meteo)
- The area you look at on the map (NASA, EOX, AWS and OpenFreeMap, which send the map pictures). Flying to a place loads the pictures around it, which shows roughly where it is. Names are never sent.
- If phone alerts are on, their text: name, place and danger. They pass through the ntfy server, and anyone who knows the topic can read them. Use `--server` for your own.

## Sources and terms

KMA, JMA, [MeteoAlarm](https://meteoalarm.org) (warnings under terms equivalent to CC BY 4.0; region outlines state no licence, so they are not included: anbu fetches them from the [public file](https://gitlab.com/meteoalarm-pm-group/documents) the first time you check a European place and keeps them on your computer), National Weather Service, USGS, GDACS, NASA FIRMS, [Open-Meteo](https://open-meteo.com) (CC BY 4.0; the free API is for non-commercial use) and [GeoNames](https://www.geonames.org) (CC BY 4.0). 

Map: [MapLibre GL JS](https://maplibre.org) (BSD-3, included), [Terrain Tiles](https://github.com/tilezen/joerd/blob/master/docs/attribution.md), [Sentinel-2 cloudless](https://s2maps.eu) by EOX (2016 edition, CC BY 4.0), NASA GIBS for Blue Marble and IMERG, [OpenFreeMap](https://openfreemap.org) © OpenMapTiles © OpenStreetMap contributors, country outlines from [Natural Earth](https://www.naturalearthdata.com) (public domain), warning areas from the National Weather Service and JMA. The typeface is [Pretendard](https://github.com/orioncactus/pretendard) (OFL 1.1, included). The close-up satellite pictures are from 2016, so a place may look different now.

Shaking follows Atkinson & Wald (2007), *Seismological Research Letters* 78(3). The water follows Bates et al. (2010), *Journal of Hydrology* 387, and de Almeida et al. (2012), *Water Resources Research* 48.

Code under the [MIT License](LICENSE).
