# Validación G · noxaluna-bot

La validación en vivo está pendiente. Integrar sobre la rama que conserva los datos. El ZIP aporta código y pruebas. Nunca sustituir el directorio de trabajo eliminando archivos de producción.

## Prueba sin red de los scripts

Desde la raíz del repositorio, con Python 3.12 y Git disponible en Linux, ejecutar `python -B -m unittest discover -s tests -v`. Los remotos de prueba son locales y temporales.

## Antes de publicar

1. Comprobar que main está al día. Mantener apagadas las automatizaciones anteriores y coordinar las pruebas de los dos repositorios si comparten token. La exclusión mutua es local a cada repositorio.
2. Conservar el SHA previo, una copia segura de los historiales y el estado de los destinos. Revisar que la rama permite guardar con el token de Actions. No reducir la protección de la rama para resolver incidencias.
3. Lanzar manualmente desde main con la opción de simulación marcada. Esta prueba consulta fuentes reales y necesita conectividad. Confirmar errores=0, enviados=0, ausencia de commits y cifras esperadas. Los contenidos de las fuentes pueden cambiar entre la simulación y el envío.
4. Verificar steam/historial.json y el último estado. La simulación puede partir de cero si falta el historial. En producción su ausencia bloquea el envío. No inicializar desde cero durante la migración.
5. Para un ensayo aislado usar una copia privada con hilos y roles de prueba configurados exclusivamente en esa copia. Elegir un lote conocido de una oferta. Comprobar título, precio, autor Juego Hispano, rol, hilo, color y enlaces. Repetir con Gratis, Eventos y una transición de Estado. No provocar caídas de servicios. El bot conserva una mención por aviso.
6. Antes de la prueba real en producción, comprobar que solo se espera el lote autorizado. Desmarcar simulación una sola vez. Cancelar la prueba si los volúmenes resultan anómalos. Verificar historial y mensajes antes de repetir en seco. No existe tope de cinco para Steam.

## Incidencias y recuperación

- Antes de cada POST se guarda una reserva por destino en steam/pendientes_discord.json. En Actions se exige su push antes de transmitir. En ejecución local ordinaria solo se escribe en disco. Las pruebas desde otra carpeta no sustituyen esta garantía. Cada envío puede suponer dos commits y dos pushes. El tiempo máximo del trabajo es de 45 minutos.
- Solo un 200 con ID de mensaje y canal coincidente se considera confirmado. Un 429 explícito permite reintentar con espera, hasta tres intentos totales. Las respuestas ambiguas, los 5xx y las desconexiones conservan la reserva. No se usa nonce, cuya ventana temporal no cubre una revisión tardía.
- Ante una reserva pendiente, detener las ejecuciones reales. Revisar el canal, autor, clave, hora UTC y registros. Si se confirma el mensaje, agregar su clave al historial existente en el mismo formato si falta. Para Estado respetar el orden de las transiciones. Eliminar únicamente la reserva verificada en el mismo commit. Si se acredita que no llegó, liberar únicamente esa reserva y simular antes de reintentar. Si hay duda, mantener el bloqueo.
- Código 20 indica errores controlados. Revisar qué se guardó antes de reejecutar. Código 1 indica un bloqueo. Los reemplazos de archivo son atómicos individualmente. No hay una transacción conjunta entre Discord, Git y todos los archivos.
- Para revertir, detener envíos y reconciliar reservas. Revertir únicamente el código, conservando los últimos historiales y la cola. Las versiones anteriores desconocen las reservas. No volver a publicar con una versión anterior mientras quede una sin resolver.
