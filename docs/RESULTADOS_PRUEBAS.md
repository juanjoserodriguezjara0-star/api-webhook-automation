# Resultados de pruebas — v1.0.0

- Suite: `python -W error::ResourceWarning -m unittest discover -s tests -v`
- Resultado local: **26 pruebas aprobadas, 0 fallidas**.
- Entorno de ejecución: Python 3.13.5.
- Dependencias externas: ninguna.
- Cobertura funcional: firma válida/inválida, modificación del cuerpo, validación de datos, importes numéricos y textuales, tamaño máximo, duplicados secuenciales y concurrentes, persistencia SQLite y endpoints HTTP.
- Prueba de humo: `GET /health` respondió HTTP 200; `send_demo_event.py` recibió HTTP 201; `GET /api/events` devolvió un evento persistido y el resumen `order.created: 1`.
- Las pruebas unitarias y de integración no requieren internet ni servicios externos.

La integración continua está configurada para Python 3.10, 3.11, 3.12 y 3.13. Los resultados en esas versiones solo deben marcarse como aprobados después de ejecutar el workflow en el repositorio de GitHub.
