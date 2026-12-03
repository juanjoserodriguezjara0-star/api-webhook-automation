# Arquitectura y seguridad

## Flujo de un evento

1. Una aplicación externa prepara un JSON de evento y calcula un HMAC-SHA256 con un secreto compartido.
2. Envía el cuerpo y la cabecera `X-Signature-256` a `POST /webhooks/orders`.
3. El servidor limita el tamaño del cuerpo y verifica la firma antes de interpretar el JSON.
4. El procesador valida los campos requeridos y las reglas del evento.
5. SQLite guarda el evento con una restricción `UNIQUE` sobre `event_id`.
6. Si el identificador ya existe, la solicitud se reconoce como duplicada y no crea otra fila.
7. `GET /api/events` entrega eventos guardados y un resumen; `GET /health` permite una comprobación simple.

## Respuestas HTTP del webhook

| Estado | Significado |
|---|---|
| `201` | Evento autenticado, válido y guardado por primera vez. |
| `200` | Evento ya recibido; no se guarda de nuevo. |
| `400` | JSON inválido o cuerpo incompleto. |
| `401` | Firma ausente o inválida. |
| `404` | Ruta no encontrada. |
| `411` | Falta `Content-Length`. |
| `413` | Cuerpo mayor que 64 KiB. |
| `422` | El JSON existe, pero no cumple las reglas del evento. |

## Decisiones técnicas

- **HMAC-SHA256:** verifica que el emisor conoce el secreto compartido y que el cuerpo firmado no cambió durante el transporte. Se usa `hmac.compare_digest` para comparar firmas.
- **Firma sobre bytes originales:** no se vuelve a serializar el JSON para verificar la firma, porque cambios de espacios, orden de claves o codificación producirían bytes distintos.
- **Idempotencia en base de datos:** la restricción única de SQLite protege el registro incluso ante solicitudes repetidas cercanas entre sí.
- **Dinero:** el monto se normaliza con `Decimal` al persistirlo; no se usan cálculos binarios de punto flotante para el almacenamiento del importe.
- **Secretos fuera del código:** el secreto llega por variable de entorno y no se imprime en logs.
- **Límite de cuerpo:** se rechazan solicitudes por encima de 64 KiB.

## Límites explícitos

Este proyecto es una demostración técnica. No tiene autenticación para consultar `/api/events`, no aplica cuotas por IP, no termina TLS, no usa una cola de tareas, no rota secretos automáticamente y no verifica el estado del pedido contra una plataforma real. Por eso el servidor enlaza a localhost de forma predeterminada. Una implementación productiva necesitaría controles adicionales y una revisión de seguridad adaptada al proveedor que emite los webhooks.
