# API & Webhook Automation — v1.0.0

Proyecto de portafolio en Python que demuestra cómo recibir notificaciones de otras aplicaciones mediante **webhooks**, verificar que sean auténticas, validar sus datos, almacenarlas de forma persistente y exponer la información mediante una API HTTP.

El caso de demostración simula eventos de pedidos de una tienda. No utiliza cuentas, credenciales ni datos reales.

## Proyectos relacionados del portafolio

- [CSV Sales Data Cleanup v4.1.1](https://github.com/juanjoserodriguezjara0-star/CSV-Sales-Data-Cleanup-) — limpieza y validación conservadora de CSV.
- [Sales Report Automation v1.2.1](https://github.com/juanjoserodriguezjara0-star/Sales-Report-Automation) — generación automatizada de informes de ventas.

## Qué demuestra

- Recepción de solicitudes HTTP `POST` y publicación de endpoints `GET`.
- Verificación de firmas HMAC-SHA256 sobre el cuerpo original de la solicitud.
- Validación de estructura y reglas del evento antes de guardarlo.
- Idempotencia: el identificador único del evento evita procesar dos veces la misma notificación.
- Persistencia con SQLite y consultas de eventos/resumen.
- Manejo explícito de errores HTTP (`400`, `401`, `404`, `411`, `413` y `422`).
- Pruebas unitarias y de integración con `unittest`.
- 26 pruebas unitarias y de integración, ejecutadas automáticamente con GitHub Actions.

## Requisitos

- Python 3.10 o posterior.
- No requiere paquetes externos. Utiliza la biblioteca estándar de Python.

## Ejecutar en Windows PowerShell

Abre una terminal en la carpeta del proyecto. Define un secreto de desarrollo de al menos 16 caracteres:

```powershell
$env:WEBHOOK_SECRET = "demo-secret-change-this-value"
```

Inicia el servidor:

```powershell
python server.py
```

El servicio queda disponible en `http://127.0.0.1:8000`.

En una segunda terminal, define el mismo secreto y envía un evento ficticio firmado:

```powershell
$env:WEBHOOK_SECRET = "demo-secret-change-this-value"
python send_demo_event.py
```

El emisor genera un ID de evento nuevo cada vez. Para probar la protección contra duplicados, reutiliza el mismo cuerpo y la misma firma en dos solicitudes; la primera respuesta será `201 processed` y la repetida `200 duplicate`.

## Endpoints

| Método | Ruta | Función |
|---|---|---|
| `GET` | `/health` | Comprueba que el servicio responde. |
| `POST` | `/webhooks/orders` | Recibe un evento de pedido firmado. |
| `GET` | `/api/events` | Lista eventos guardados y un resumen. |

Ejemplo de consulta:

```text
http://127.0.0.1:8000/api/events?limit=20
```

`limit` admite valores entre 1 y 100.

## Formato del webhook

Archivo de ejemplo: `examples/order_created.json`.

```json
{
  "event_id": "evt_demo_001",
  "event_type": "order.created",
  "data": {
    "order_id": "ORD-DEMO-001",
    "amount": "129900.00",
    "currency": "COP",
    "status": "paid"
  }
}
```

El emisor debe incluir la cabecera `X-Signature-256` con el formato `sha256=<hexadecimal HMAC-SHA256>`. La firma se calcula sobre los bytes exactos del cuerpo HTTP usando el secreto compartido.

### Reglas aceptadas

- `event_id`: identificador único de 1 a 100 caracteres seguros.
- `event_type`: `order.created` u `order.updated`.
- `data.order_id`: identificador de pedido de 1 a 64 caracteres seguros.
- `data.amount`: número positivo y finito.
- `data.currency`: código de tres letras mayúsculas, por ejemplo `COP`.
- `data.status`: `pending`, `paid`, `cancelled` o `delivered`.
- Tamaño máximo del cuerpo: 64 KiB.

## Pruebas

Ejecuta toda la suite desde la raíz del proyecto:

```powershell
python -m unittest discover -s tests -v
```

Las pruebas no necesitan conexión a internet ni un servicio externo.

## Persistencia

Los eventos se guardan en `data/events.sqlite3` por defecto. Se puede cambiar la ruta mediante `DATABASE_PATH`:

```powershell
$env:DATABASE_PATH = "data/demo.sqlite3"
```

## Seguridad y límites

- No guardes secretos en el repositorio. `WEBHOOK_SECRET` se configura mediante una variable de entorno.
- El servidor escucha en `127.0.0.1` por defecto. La ruta de consulta `/api/events` no tiene autenticación y se diseñó para la demostración local; no expongas el servicio directamente a internet ni uses datos personales o comerciales reales.
- Para producción se necesitarían autenticación/autorización para la API de consulta, HTTPS mediante un proxy inverso, gestión/rotación de secretos, límites de tráfico, observabilidad, copias de seguridad y políticas de retención.
- Este ejemplo valida la autenticidad y estructura del evento, pero no confirma pagos con una pasarela ni reemplaza la consulta del sistema de origen.
- Los eventos duplicados se identifican por `event_id`; el sistema no intenta deduplicar pedidos con IDs distintos.
- No se implementa una cola distribuida ni reintentos de tareas posteriores. La persistencia SQLite es apropiada para una demostración local, no una arquitectura de alta disponibilidad.

Consulta `docs/ARQUITECTURA_Y_SEGURIDAD.md` para conocer el flujo y los límites del diseño.
