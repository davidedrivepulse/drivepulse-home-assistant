# DrivePulse for Home Assistant

Sensors and trip events from your car, sent by the DrivePulse app, with **no YAML to write**.

[![Open your Home Assistant instance and show this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=davidedrivepulse&repository=drivepulse-home-assistant&category=integration)

| Last trip, compact card | Trips, full card |
|---|---|
| [![Last trip, compact card](docs/cards/last-trip-compact.png)](cards) | [![Trips, full card](docs/cards/trips-full.png)](cards) |

Ready dashboard cards, nothing else to install: the YAML is in the [`cards`](cards) folder, how to add one is in [Dashboard cards](#dashboard-cards). Pictures from a test Home Assistant with made-up trips.

DrivePulse reads your car through an OBD2 adapter. This integration gives the app a private address (a webhook) in your Home Assistant, and turns what the app sends into a device per vehicle with its sensors. The app sends data only to your Home Assistant, and only if you turn sending on: no account and no server of ours in the middle.

> This integration replaces the YAML block the app's help page used to show. If you pasted that block into `configuration.yaml`, remove it before adding the integration, or you will have the same sensors twice.

## What you get

For each vehicle (named as in the app) one device, **without the VIN** (the app never sends it), with:

| Entity | What it is |
|---|---|
| Fuel level / Battery level | Fuel tank percentage, or the high-voltage battery charge of an electric car. Only the one your car reports appears. |
| Range | Estimated range, when the car gives it |
| Odometer | Total distance as the car reads it, ready for maintenance reminders. From DrivePulse 3.6.3 it is only the car's own number: it no longer switches to the app's estimate when the car gives nothing |
| Odometer (estimate) | The app's own estimate: the km you typed in the app (or the car gave once) plus the trips since. Appears with DrivePulse 3.6.3 or later. Use it if your car never gives its odometer |
| 12 V battery | The car's 12 V battery voltage |
| Coolant temperature | Engine coolant |
| Trouble codes | Number of fault codes; the codes themselves (for example `P0420`) are in the `codes` attribute |
| Last trip | Distance of the last trip. Duration, average and maximum speed, consumption are attributes |
| Last trip duration, average speed, maximum speed, average consumption | The same numbers of the last trip as their own sensors, with a unit and a history. The consumption appears with the first trip that has it: litres per 100 km, or kWh per 100 km for an electric car |
| Trip in progress | On from the start of a trip to its end. A false start that the app drops (fewer than 5 GPS points) turns it off again, without a `drivepulse_trip_end` |
| Adapter connected | Whether the app is talking to the car right now |
| Parked at home | Whether the last trip ended inside a Home place saved for this car in the app. It appears after the first trip with **Car at home at trip end** switched on in the app (off by default). **Unknown** when the app cannot say: no Home place for this car, or GPS lost before the car stopped. During a trip it keeps the last value: **Trip in progress** tells you the car is moving |
| Parking | A tracker on the map: where the car stopped at the end of the last trip. It appears after the first trip with **Parking location** switched on in the app (DrivePulse 3.6.8 or later, off by default). The attribute `parked_at` is when the trip ended. **Unknown** when the last trip came without a spot: the switch turned off, or no GPS at the end. Only a trip end moves it: a trip sent again or closed when the app opened again never does |
| Fuel (litres), Speed, Engine speed | Appear when the car reports them; speed and engine speed are disabled by default (turn them on if you want them) |
| Extended readings | Oil, intake, outside, gearbox, catalyst and exhaust temperatures, particulate filter (DPF) temperature, load, soot and **DPF regenerating**, AdBlue level, high-voltage battery health and temperature, distances since the codes were cleared, and more. Each appears when the car first reports it. The ones that change every second (engine load, pedal, air flow, fuel trims, torque, power, ...) are disabled by default |
| Custom PIDs | Every custom PID you set up in the app becomes a sensor named as in the app, from its first value. Rename it or change its unit in the app and the same sensor follows, with its history. A known unit (°C, V, A, kW, kWh, kPa, mbar, bar, psi, km/h, km, L, s, g, ...) gives Home Assistant's matching device class, so it can convert the unit; any other unit is shown as typed. `measured_at` is the time of the reading |

When the car does not give a value, the entity shows **Unavailable** instead of a wrong number. The odometer, the odometer estimate, the range and the trouble codes keep their last known value between messages, because the app only sends them at the end of a trip. So do the AdBlue level, the high-voltage battery health and the distances since the codes were cleared or since the last DPF regeneration, which the car only gives while the adapter is connected.

### When the car reads a value wrong

Some cars answer a standard reading with a wrong number (for example a battery charge that is always 0) while a custom PID in the app reads it right. Then open **Settings > Devices & services > DrivePulse > Configure > Values from custom PIDs**, pick the vehicle, and choose the custom PID for that sensor. The built-in sensor (with its icon, history and device class) and the trip events then use the custom PID's value instead, and the sensor shows it in the `source_pid` attribute. Empty the field to go back to the app's value. When Home Assistant knows both units the value is converted (a PID in mV for the 12 V battery in V); a unit of another kind (°C for a battery charge) is refused. This works for Battery level, Fuel level, Range, Odometer, 12 V battery, Coolant temperature, Fuel, Speed and Engine speed. The option appears once the car has sent its first custom PID.

### Events for automations

These events are fired on the Home Assistant bus, so you can automate "the car left" and "the car arrived":

| Event | When | Data |
|---|---|---|
| `drivepulse_trip_start` | a trip starts | `vehicle`, `device_id`, `sent_at`, `obd_at`, `fuel_level_pct`, `odometer_km`, `odometer_estimated_km`, `battery_voltage`, ... |
| `drivepulse_trip_end` | a trip ends | the same, plus `trip` (distance, duration, average and maximum speed, consumption, `odometer_km` at the end of the trip and `odometer_source`: `cluster` both ends read from the car, `cluster_end` the end read from the car, `app` the app's estimate, `null` none) |
| `drivepulse_trip_resent` | you send a saved trip again from the trip's page in the app | `vehicle`, `device_id`, `sent_at`, `trip` |

`sent_at` is when the app sent the message, `obd_at` is when the app last heard from the car: at the end of a trip, with the engine already off, it can be older than `sent_at`, and it is `null` if the car never answered.

Both `drivepulse_trip_start` and `drivepulse_trip_end` also carry `custom`: your custom PIDs by their key, for example `custom.cp3` is `{name: Oil, value: 64, unit: °C}`. The key stays the same when you rename the PID (it is the `pid` attribute of the sensor); `value` is `null` when the car did not answer.

A trip sent again is never a `drivepulse_trip_end`, so "the car arrived" automations do not run for an old trip. It becomes the **Last trip** only if it is the same trip (for example sent again after a correction) or a more recent one, and then **Parked at home** changes with it; it changes no other entity.

A trip left open when the phone stopped the app is closed by the app when it opens again, maybe hours later. If it is the same trip as the **Last trip** or a more recent one (same rule as a trip sent again), it becomes the **Last trip**, turns **Trip in progress** off and sets **Parked at home**; an older one changes nothing. It is never a `drivepulse_trip_end`. Without a network the app keeps only the most recent one waiting: send the others by hand with **Send to Home Assistant** in the trip.

**Parked at home** changes only with the **Last trip**: at the end of a trip, or with a trip sent again or closed when the app opened again that becomes the last trip. A trip from home to home leaves it on, so to act at every arrival home use the `drivepulse_trip_end` event with `trip.ended_at_home` set to `true`.

Only the numbers above are sent: **no VIN, no addresses, never the route**. About places there are two things, each with its own switch in the app, both off by default: the yes or no of **Parked at home** (the phone works it out from the Home places saved for that car), and the spot of **Parking** (latitude, longitude and time, at the end of a trip only). They go only to your Home Assistant, never to us. Home Assistant already knows where your phone is.

## Automation examples

Paste one in **Settings > Automations & scenes > Create automation > Create new automation**, then **⋮ > Edit in YAML**. In these examples the car is called "My car": use your car's name as Home Assistant shows it (a car called Golf has `sensor.golf_trouble_codes`). Replace `notify.notify` with your phone, for example `notify.mobile_app_marks_iphone`.

### Low fuel

At the end of a trip, when less than 20 % is left. On an electric car use `hv_soc_pct`.

```yaml
alias: "DrivePulse: low fuel"
triggers:
  - trigger: event
    event_type: drivepulse_trip_end
conditions:
  - condition: template
    value_template: >
      {{ trigger.event.data.fuel_level_pct is number
         and trigger.event.data.fuel_level_pct < 20 }}
actions:
  - action: notify.notify
    data:
      title: "Low fuel"
      message: >
        {{ trigger.event.data.vehicle }}:
        {{ trigger.event.data.fuel_level_pct | round(0) | int }} % left in the tank.
```

### New trouble code

Only codes that were not there before; the same code does not notify twice.

```yaml
alias: "DrivePulse: new trouble code"
triggers:
  - trigger: state
    entity_id: sensor.my_car_trouble_codes
conditions:
  - condition: template
    value_template: >
      {% set before = trigger.from_state.attributes.codes | default([])
         if trigger.from_state is not none else none %}
      {% set after = trigger.to_state.attributes.codes | default([]) %}
      {{ before is not none
         and trigger.from_state.state not in ['unknown', 'unavailable']
         and after | reject('in', before) | list | count > 0 }}
actions:
  - action: notify.notify
    data:
      title: "New trouble code"
      message: >
        {% set before = trigger.from_state.attributes.codes | default([]) %}
        {{ trigger.to_state.attributes.codes | reject('in', before) | join(', ') }}:
        open DrivePulse to see what it means and whether you can drive.
```

What a code means, whether you can keep driving and what to check before the garage: [fault codes explained](https://drivepulse.it/codici-errore_en), in 10 languages (for example [Italian](https://drivepulse.it/codici-errore) and [German](https://drivepulse.it/codici-errore_de)).

### Low 12 V battery

Below 12 V for more than a minute, so the dip while cranking does not count. The OBD reading is usually 0.2-0.4 V lower than a multimeter's.

```yaml
alias: "DrivePulse: low 12 V battery"
triggers:
  - trigger: numeric_state
    entity_id: sensor.my_car_12_v_battery
    below: 12
    for: "00:01:00"
actions:
  - action: notify.notify
    data:
      title: "Low 12 V battery"
      message: >
        {{ states('sensor.my_car_12_v_battery') }} V. With the engine off the
        battery is low on charge; with the engine running the alternator is not
        charging. Run the battery test in DrivePulse.
```

### Trip summary

```yaml
alias: "DrivePulse: trip summary"
triggers:
  - trigger: event
    event_type: drivepulse_trip_end
conditions:
  - condition: template
    value_template: >
      {{ trigger.event.data.trip is defined
         and trigger.event.data.trip.distance_km is number }}
actions:
  - action: notify.notify
    data:
      title: "{{ trigger.event.data.vehicle }}: trip finished"
      message: >
        {% set t = trigger.event.data.trip %}
        {{ '%.1f' | format(t.distance_km) }} km
        {%- if t.duration_min is number %} in {{ t.duration_min | round(0) | int }} min{% endif %}
        {%- if t.avg_speed_kmh is number %}, average {{ t.avg_speed_kmh | round(0) | int }} km/h{% endif %}
        {%- if t.avg_consumption_l_100km is number %}, {{ '%.1f' | format(t.avg_consumption_l_100km) }} l/100 km{% endif %}.
```

### Inspection reminder

First create a date helper: **Settings > Devices & services > Helpers > Create helper > Date and/or time**, name **Car inspection**, date only. Every time you arrive in the 30 days before that date, you get a reminder with the odometer (the car's number, or the app's estimate when the car gives none).

```yaml
alias: "DrivePulse: inspection reminder"
triggers:
  - trigger: event
    event_type: drivepulse_trip_end
conditions:
  - condition: template
    value_template: >
      {% set ts = state_attr('input_datetime.car_inspection', 'timestamp') %}
      {% set days = ((ts - as_timestamp(today_at())) / 86400) | round(0) | int
         if ts is number else -1 %}
      {{ 1 <= days <= 30 }}
actions:
  - action: notify.notify
    data:
      title: "Inspection coming up"
      message: >
        {% set ts = state_attr('input_datetime.car_inspection', 'timestamp') %}
        {% set days = ((ts - as_timestamp(today_at())) / 86400) | round(0) | int %}
        {{ trigger.event.data.vehicle }}: the inspection is due
        in {{ days }} {{ 'day' if days == 1 else 'days' }}.
        {%- set km = trigger.event.data.odometer_km
             if trigger.event.data.odometer_km is number
             else trigger.event.data.odometer_estimated_km %}
        {%- if km is number %}
        Odometer: {{ '{:,}'.format(km | round(0) | int) }} km.{% endif %}
```

### Dashboard card

**Edit dashboard > Add card > Manual**, paste:

```yaml
type: vertical-stack
cards:
  - type: tile
    entity: binary_sensor.my_car_trip_in_progress
    name: Driving
  - type: grid
    columns: 2
    square: false
    cards:
      - type: tile
        entity: sensor.my_car_fuel_level
        name: Fuel
      - type: tile
        entity: sensor.my_car_12_v_battery
        name: 12 V battery
      - type: tile
        entity: sensor.my_car_trouble_codes
        name: Trouble codes
      - type: tile
        entity: sensor.my_car_odometer
        name: Odometer
  - type: entities
    title: Last trip
    entities:
      - entity: sensor.my_car_last_trip
        name: Distance
      - type: attribute
        entity: sensor.my_car_last_trip
        attribute: duration_min
        name: Duration
        suffix: min
      - type: attribute
        entity: sensor.my_car_last_trip
        attribute: avg_consumption_l_100km
        name: Average consumption
        suffix: l/100 km
      - type: attribute
        entity: sensor.my_car_trouble_codes
        attribute: codes
        name: Codes
  - type: history-graph
    title: 12 V battery, last 7 days
    hours_to_show: 168
    entities:
      - entity: sensor.my_car_12_v_battery
```

The same examples, in English and Italian: [drivepulse.it/home-assistant_en](https://drivepulse.it/home-assistant_en).

## Dashboard cards

Three ready cards for your trips are in the [`cards`](cards) folder. They use only cards that come with Home Assistant, so there is nothing else to install. Every file has comments that say what each part shows and what to change.

| File | What it shows |
|---|---|
| [`last-trip-compact.yaml`](cards/last-trip-compact.yaml) | The last trip in four tiles: distance, duration, consumption, average speed |
| [`trips-full.yaml`](cards/trips-full.yaml) | Driving / adapter / at home, the last trip, the car, kilometres per week, consumption per trip and the trips of the last 7 days |
| [`parking-spot.yaml`](cards/parking-spot.yaml) + [`parking-map.yaml`](cards/parking-map.yaml) | Where the car was parked at the end of the last trip, on a map, taken from your phone |

The pictures below come from a test Home Assistant with made-up trips.

| Compact | Full |
|---|---|
| ![Last trip, compact card](docs/cards/last-trip-compact.png) | ![Trips, full card](docs/cards/trips-full.png) |

### Add a card

1. Open the file you want in the `cards` folder and copy everything in it.
2. In Home Assistant open your dashboard, then **⋮ > Edit dashboard > Add card**, scroll to the bottom and pick **Manual**.
3. Paste, then replace `my_car` with your car's name as Home Assistant shows it: a car called Golf has `sensor.golf_last_trip`. To check, open **Settings > Devices & services > DrivePulse** and click your car.
4. **Save**.

Before your first trip some tiles say the entity is not available: the last trip sensors appear with the first trip, and the consumption sensor with the first trip that has a consumption. On an electric car use `sensor.my_car_last_trip_average_electric_consumption` (kWh per 100 km) where the cards say consumption, and Battery level instead of Fuel level. If your car never gives its odometer, use `sensor.my_car_odometer_estimate` for the kilometres per week.

The app does not send an eco score or the route of a trip to Home Assistant, so the cards do not show them.

### Parking map

The DrivePulse app never sends a position to Home Assistant. The parking map takes it from your phone: when a trip ends, a sensor copies the position of your phone's tracker and keeps it until the next trip. It needs the [Home Assistant Companion app](https://companion.home-assistant.io/) on the phone of whoever drives the car, with location turned on.

1. Paste the whole of [`parking-spot.yaml`](cards/parking-spot.yaml) in your `configuration.yaml`. If it already has a `template:` line, paste only the lines below `template:` under yours.
2. Replace `My car` with your car's name as the app shows it, and `device_tracker.my_phone` with your phone's tracker (**Settings > Devices & services > Entities**, search `device_tracker`).
3. **Developer tools > YAML > Template entities** to load it. A new sensor, **My car parking spot**, appears; it gets a position at the end of the next trip.
4. Add [`parking-map.yaml`](cards/parking-map.yaml) as a card, as above.

The spot is where your phone is when the trip end reaches Home Assistant, not where it was when the car stopped. The app ends a trip a little after the car stops, sometimes a few minutes after. If you get out and walk away at once, the spot can be where you had walked to, not where the car is. If you stay by the car until the trip ends in the app, the spot is right. It is the phone's last position known to Home Assistant at that moment, so it is as precise as the Companion app's location updates. A trip end that reaches Home Assistant more than 10 minutes late (no connection when the trip ended, the app sends it later) does not move the spot, because by then the phone may be somewhere else.

## Install

You need the DrivePulse app with the **Send to Home Assistant** screen: on iPhone, version 3.5.9 or later. On Android, version 3.6.6 or later.

### 1. From the Marketplace

On Home Assistant 2026.11 or later:

1. In Home Assistant open **Settings > Marketplace**.
2. Search for **DrivePulse**, open it and select **Install**.
3. Home Assistant opens the DrivePulse setup: go on from step 2 below. If it does not open, a repair under **Settings > System > Repairs** tells you when a restart is needed.

DrivePulse is in the Marketplace catalog, so there is no link to add and no GitHub account is needed. The badge at the top of this page opens it in your Home Assistant.

On Home Assistant older than 2026.11 there is no Marketplace: open **HACS**, search for **DrivePulse**, select **Download** and restart Home Assistant.

If you installed it with HACS, nothing changes: Home Assistant moves it to the Marketplace when it updates, and the integration keeps working and keeps receiving updates.

### 2. Add the integration

1. **Settings → Devices & services → Add integration → DrivePulse.**
2. Select **Submit.** Home Assistant shows the **webhook address**. Copy it.
   (You can see it again at any time: Settings → Devices & services → DrivePulse → **Configure**.)

### 3. Paste the address in the app

1. In the DrivePulse app open **Send to Home Assistant** in the settings, turn on **Send the data**, and paste the address in **Webhook address**.
2. Tap **Test send**: the app says the server answered, and the car's device appears in Home Assistant with its entities, still without values. The test never sends a trip and never changes the last trip.
3. Drive. The values fill in with the first trip.

To see a trip you already drove, open it in the app and choose **Send to Home Assistant** from its export menu (only while sending is on).

That is all. No YAML.

### Away from home

The phone is on mobile data while you drive, so a home address (`http://homeassistant.local:8123/...`) only works on your home Wi-Fi or through a VPN. The start of a trip (in front of the house) and the end (when the phone is back on Wi-Fi) normally arrive; the app retries them for ten minutes. To receive everything on the road:

- use a VPN such as Tailscale and the address with the VPN name or IP, **or**
- use the HTTPS address of your Home Assistant (Nabu Casa or your own domain): `https://<your address>/api/webhook/<id>`, and turn off **Local network only** in **Configure > Network** (by default the webhook accepts only your local network).

The webhook id in the address is the secret: anyone who has it can send data to your Home Assistant. Do not publish it.

## Notes

- One device per vehicle **name**. If you rename a vehicle in the app, a new device appears; delete the old one in Home Assistant (**Settings > Devices & services > DrivePulse**, open the device, **Delete**): the integration forgets that vehicle, so it does not come back after a restart and no longer counts against the limit. A vehicle with a trip in progress cannot be deleted until the trip ends.
- Up to 20 vehicles per webhook; anything beyond that is ignored.
- Messages the integration does not know are accepted and ignored, so a newer app does not show errors.
- **DrivePulse 3.6.3 and the odometer.** Up to app 3.6.2, `odometer_km` took the app's estimate at the end of a trip when the car gave nothing, so on cars where the two differ the **Odometer** sensor jumped back and forth. From 3.6.3 `odometer_km` is only the car's reading (empty when the car did not give it), and the app's estimate is in the new `odometer_estimated_km` field and the **Odometer (estimate)** sensor. A value that came from an older app may be an estimate, so at the first message from 3.6.3 it is dropped: **Odometer** is unavailable until the car gives a reading, and from then on keeps the car's last reading. If your car never gives its odometer, use **Odometer (estimate)** in your automations and dashboards. **Odometer (estimate)** can go down (you correct the km in the app, or delete a trip); a `utility_meter` on it ignores a drop by default. Update this integration to 0.3.0 before or with the app.
- The message format is in [schema/drivepulse-schema-2.json](schema/drivepulse-schema-2.json) (JSON Schema 2020-12; apps up to 3.6.2 send [schema 1](schema/drivepulse-schema-1.json)), for anyone who wants to receive DrivePulse messages somewhere else. It lists every key the app sends today. A newer app can add keys: ignore the ones you do not know. None of them will ever be a position, an address or the VIN.
- Needs Home Assistant 2024.12 or newer.

## Troubleshooting

| What the app shows | What it means |
|---|---|
| "Delivered" | Everything works. |
| "The server answered 404" | The webhook id is wrong, or the integration is not added. |
| "The server answered 400" | The message was not understood: update the integration. |
| "Address not reachable" | The phone cannot reach Home Assistant from where it is (see *Away from home*). |

Logs: `Settings → System → Logs`, filter `drivepulse`; for details add `logger: logs: custom_components.drivepulse: debug` to `configuration.yaml`.

## Development

```
pip install -r requirements_test.txt
pytest
```

## License

MIT, see [LICENSE](LICENSE).
