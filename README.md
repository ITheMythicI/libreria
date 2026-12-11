# Librería (Django + Docker + PostgreSQL + django-allauth)

Aplicación web desarrollada para la materia **Desarrollo Web FullStack 2** (Instituto Tecnológico de La Laguna).

## Requisitos previos

- [Docker](https://docs.docker.com/get-docker/) y Docker Compose v2 (`docker compose`).
- Git.

## Cómo arrancar el proyecto desde cero

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/ITheMythicI/libreria.git
   cd libreria
   ```

2. **Crear el archivo `.env` a partir de `.env.ejemplo`:**
   ```bash
   cp .env.ejemplo .env
   ```

3. **Configurar las variables mínimas en `.env`:**
   - `SECRET_KEY`: genera una clave segura (por ejemplo con `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`).
   - `PUERTO`: puerto local en el que se publicará la aplicación (por omisión `8000`).
   - `POSTGRES_PASSWORD` y `DATABASE_URL`: deben coincidir con la misma contraseña de PostgreSQL.
   - *(Opcional)* Llaves OAuth (`GITHUB_CLIENT_ID`/`GITHUB_SECRET`, `GOOGLE_CLIENT_ID`/`GOOGLE_SECRET`, `DISCORD_*`, `GITLAB_*`).
   - *(Opcional)* Configuración SMTP (`EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_SSL`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`). Si se dejan vacías, Django imprimirá los correos en la consola del contenedor.

4. **Construir las imágenes y levantar los contenedores:**
   ```bash
   docker compose up -d --build
   ```

5. **Aplicar las migraciones de la base de datos:**
   ```bash
   docker compose exec web python manage.py migrate
   ```

6. **Crear un superusuario (opcional para acceder a `/admin/`):**
   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

7. **Ejecutar la batería de pruebas:**
   ```bash
   docker compose exec web python manage.py test
   ```

8. **Abrir en el navegador:**
   `http://127.0.0.1:8000/` (o el puerto definido en `PUERTO`).

## URLs de retorno (Callback) para OAuth en desarrollo

- GitHub: `http://127.0.0.1:8000/cuentas/github/login/callback/`
- Google: `http://127.0.0.1:8000/cuentas/google/login/callback/`
- Discord: `http://127.0.0.1:8000/cuentas/discord/login/callback/`
- GitLab: `http://127.0.0.1:8000/cuentas/gitlab/login/callback/`

## Detener los contenedores

```bash
docker compose down
```
Para borrar también el volumen de PostgreSQL: `docker compose down -v`.
