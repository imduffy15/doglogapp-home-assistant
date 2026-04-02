# DogLog Home Assistant Integration

Log pet events from Home Assistant automations to [DogLog](https://doglogapp.com).

## Installation

### Via HACS (recommended)
1. In HACS, go to **Integrations → Custom repositories**
2. Add `https://github.com/imduffy15/doglogapp-home-assistant` as an **Integration**
3. Search for "DogLog" and install
4. Restart Home Assistant

### Manual
Copy `custom_components/doglogapp/` into your HA `config/custom_components/` directory and restart.

## Getting Your Token

The integration authenticates using a Firebase refresh token sniffed from the DogLog iOS app. You only need to do this once — the token doesn't expire unless revoked.

1. Install [Charles Proxy](https://www.charlesproxy.com) on your Mac and trust its SSL certificate on your iPhone
2. Open DogLog on your iPhone while proxying through Charles
3. In Charles, find the request to `identitytoolkit.googleapis.com` → `verifyAssertion`
4. In the response JSON, copy the `refreshToken` value

In Home Assistant:
1. Go to **Settings → Integrations → Add Integration** and search for **DogLog**
2. Paste the refresh token

## Automations

Once installed, use the `doglogapp.log_event` service in automations:

```yaml
automation:
  - alias: "Log toilet break when back door opens"
    trigger:
      - platform: state
        entity_id: binary_sensor.back_door
        to: "on"
    action:
      - service: doglogapp.log_event
        data:
          event_type: pee
          notes: "Auto-logged via back door sensor"
```

### Supported event types

`food`, `treat`, `walk`, `pee`, `poop`, `water`, `medicine`, `grooming`, `training`, `teeth_brushing`, `sleep`, `vaccine`, `blood_glucose`, `weight`, `temperature`, `event`

## Sensors

Each dog in your pack gets a device with timestamp sensors:
- **Last Food** — when your dog last ate
- **Last Walk** — last walk time
- **Last Pee** / **Last Poop** — last toilet event times
- **Last Water**, **Last Treat**, **Last Medicine**, **Last Grooming**, **Last Training**

Use these in automations, dashboards, or with `template:` sensors to compute "time since last event".

> **Note:** Sensors are created for dogs present in your pack at setup time. If you add a new dog to your DogLog pack later, restart Home Assistant for the new dog's sensors to appear.

## Limitations

- Only one DogLog pack can be configured per Home Assistant instance.
- If your refresh token is revoked (e.g. after a Google password change), go to **Settings → Integrations → DogLog → Re-authenticate** and supply a new token obtained via Charles Proxy.
