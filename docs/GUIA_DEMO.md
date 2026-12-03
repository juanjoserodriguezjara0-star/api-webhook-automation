# Guía de demostración

## Terminal 1: iniciar el servicio

```powershell
$env:WEBHOOK_SECRET = "demo-secret-change-this-value"
python server.py
```

## Terminal 2: enviar una notificación firmada

```powershell
$env:WEBHOOK_SECRET = "demo-secret-change-this-value"
python send_demo_event.py
```

El resultado esperado del primer envío es similar a:

```json
{"status":"processed","event_id":"demo-..."}
```

La respuesta HTTP será `201`.

## Consultar el evento

Abre `http://127.0.0.1:8000/api/events` en el navegador. También puedes usar:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/api/events?limit=20
```

## Ejecutar pruebas

```powershell
python -m unittest discover -s tests -v
```

Las pruebas levantan un servidor temporal en un puerto local y usan una base de datos temporal. No llaman a servicios de internet.
