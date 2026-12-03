# Publicación en GitHub

1. Crea un repositorio público vacío llamado `api-webhook-automation` bajo tu cuenta.
2. No marques la opción para agregar README, `.gitignore` ni licencia, porque esos archivos ya están incluidos.
3. Sube el contenido de este paquete a la raíz del repositorio (no subas la carpeta contenedora `api_webhook_automation`).
4. Espera a que GitHub Actions ejecute `.github/workflows/tests.yml`.
5. Verifica que el workflow **Python tests** termine correctamente en Python 3.10, 3.11, 3.12 y 3.13.
6. Agrega la descripción y los topics indicados en `docs/DESCRIPCION_GITHUB.md`.

No publiques valores reales de `WEBHOOK_SECRET`. El archivo `.env.example` solo contiene un marcador de posición.
