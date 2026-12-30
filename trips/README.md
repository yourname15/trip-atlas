# Private Local Trips (`trips/local/`)

Put your personal trips (real hotel addresses, private itineraries, personal photos, or copyrighted excerpts kept strictly for offline reading) under `trips/local/<trip-name>/`.

Everything under `trips/local/` is excluded by `.gitignore` and will **never** be committed to Git or pushed to GitHub.

```bash
trip-atlas init trips/local/my-trip --provider gaode
trip-atlas validate trips/local/my-trip
trip-atlas build trips/local/my-trip -o dist/my-trip.html
```
