# Run Next

Plataforma distribuida de cronometraje deportivo,
registro de recorridos GPS y administracion de carreras.

## Componentes

- Mobile: registro GPS y checkpoints manuales.
- Core: nucleo central de operaciones.
- Relay: intermediario de sincronizacion remota.
- Station: captura de video y reconocimiento de dorsales.
- Shared: contratos y protocolos de comunicacion.
- Infrastructure: configuracion y despliegue.
- Docs: documentacion tecnica.

## Arquitectura

El nucleo central funciona desde una computadora local.
Los dispositivos registran informacion sin depender de
una conexion permanente a internet.

El servidor Relay permite sincronizar los registros
cuando los dispositivos recuperan conectividad.

## Tecnologias

- Flutter y Kotlin.
- Python y FastAPI.
- PostgreSQL y SQLite.
- React y TypeScript.
- OpenCV y FFmpeg.

## Estado

Proyecto en desarrollo.
