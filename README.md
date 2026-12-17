# Según Vicho

Reporte de surf para **Matanzas, Puertecillo y Topocalma** (VI Región, Chile). Dice adónde ir, a qué hora y qué esperar, con la mediana de varias fuentes en vez de confiar en una sola.

**En línea:** https://vicentee.github.io/segun-vicho/

## Qué muestra

- **Veredicto:** spot, ventana y nivel (épico, bueno, igual sale, no pasa), con los cuatro datos que deciden: ola en la rompiente, período, energía (kJ, misma escala que Surf-Forecast) y viento, la tabla sugerida y el botón a la cámara cuando el spot tiene una.
- **Cómo cambió:** si el pronóstico de cada spot mejoró o empeoró respecto de la corrida de hace 6 y 24 horas, y por qué (ola, viento o período).
- **La semana:** un calendario de horas: cada día es una barra de 6 a 20 h coloreada según cómo está cada hora en el mejor spot, con la ventana en ámbar y el mejor día marcado. A la derecha, el puntaje de 0 a 10 de cada spot. Los días 8 a 10 son tendencia.
- **El día:** gráfico hora a hora de ola, swell, viento y marea, con un punto que marca la hora actual. Debajo, una tabla cada 3 horas (nivel, ola, período, energía, viento y marea) con las mismas columnas todos los días, y los otros spots.
- **Preguntar (?):** chat que responde con el mismo pronóstico: cómo viene la semana, qué día y spot conviene, y qué tabla usar (tipo, largo, ancho y litros) según estatura, peso, nivel y tablas que usas. Son reglas, sin servidor ni IA externa.
- **Por qué:** qué dijo cada fuente, cuáles se descartaron y la confianza de la recomendación.
- **¿Cómo estuvo?:** después de surfear registras spot, hora, cómo estuvo y si el tamaño y el viento fueron como se pronosticó. Se guarda en el celular y se envía como issue: un bot lo compara con el pronóstico de esa hora y responde con la calibración acumulada (ver [Calibración](#calibración)).

## Cómo calcula

1. Trae modelos de oleaje (NOAA GFS-Wave, Météo-France, DWD GWAM) y de viento (ECMWF, NOAA GFS, DWD ICON, Météo-France, UK Met Office, Canadá GEM, Japón JMA) desde [Open-Meteo](https://open-meteo.com), más Surf-forecast, Wisuki y los modelos regionales de Windguru (Zephr-HD 3 km y WRF 12 km), que en el viento cuentan doble (`web.json`).
2. Por cada hora y variable calcula la mediana y la dispersión robusta (MAD), descarta lo que se aleja demasiado y usa la mediana de lo que queda.
3. Guarda las corridas de las últimas 30 horas (`hist` dentro de `index.html`) para comparar el pronóstico actual con el anterior. El historial se lee del `index.html` publicado.
4. Estima el tamaño en la rompiente y un puntaje por spot según tamaño, período, dirección del swell, viento respecto de la orientación de cada punta, mar de viento y marea.

| Archivo | Qué hace |
|---|---|
| `build.py` | Trae los datos, corta outliers, calcula medianas y escribe `index.html` |
| `template.html` | La página: diseño, puntaje, textos y el registro de sesiones |
| `scrape.py` | Lee Surf-forecast, Wisuki y Windguru y escribe `web.json` |
| `ci.py` | Para la Action: edad del reporte publicado y salud de las fuentes |
| `calibrar.py` | Compara las sesiones registradas con el pronóstico y sugiere ajustes |
| `marca/` | Sistema del ícono (la roca de Matanzas): `icono.py` genera los SVG, `index.html` es la hoja de marca |
| `icons/`, `manifest.webmanifest` | Íconos y datos para instalar la app en el celular |

## Actualización

La GitHub Action `actualizar.yml` publica el sitio con GitHub Pages **sin hacer commits**: `index.html` y `web.json` no viven en el repo, solo en el sitio publicado.

1. Corre cada hora, pero solo construye si el reporte publicado tiene más de 5,5 horas (≈ 4 veces al día). GitHub atrasa o se salta corridas programadas: intentar cada hora compensa eso.
2. Baja del sitio el `index.html` y el `web.json` anteriores (historial y último dato de los sitios web).
3. Lee Surf-forecast, Wisuki y Windguru (`scrape.py` → `web.json`), trae los modelos de Open-Meteo y construye `sitio/index.html` (`build.py`).
4. Si alguna fuente no respondió, abre o actualiza un issue con la etiqueta `fuentes`; lo cierra cuando todas vuelven.
5. Publica la carpeta `sitio/` en Pages.

También corre al cambiar `template.html`, `build.py`, `scrape.py`, `ci.py`, los íconos o la marca, y a mano desde Actions → *Run workflow*. Si `web.json` tiene más de 36 horas, se ignora y la mediana usa solo los modelos.

Requiere **Settings → Pages → Source: GitHub Actions**.

```bash
python3 -I scrape.py web.json
python3 -I build.py template.html web.json index.html          # local: el historial sale del mismo index.html
python3 -I build.py template.html web.json sitio/index.html previo/index.html   # como en la Action
```

## Calibración

El puntaje usa parámetros fijados a ojo (`k`, `lo`, `hi` por spot, la tabla de dirección del swell y los cortes de nivel). Las sesiones registradas sirven para ajustarlos con datos:

1. En la página, **¿Fuiste hoy? → Cómo estuvo**. Elige spot, hora y cómo estuvo; tamaño, viento y nota son opcionales.
2. **Guardar y enviar** abre GitHub con un issue `Sesión: …` listo: toca *Create*. **Solo guardar** lo deja en el celular para enviarlo después.
3. La Action `sesiones.yml` lo compara con el pronóstico de esa hora, responde con el acumulado por spot, le pone la etiqueta `sesion` y lo cierra. Solo procesa issues del dueño del repo.
4. `python3 -I calibrar.py` muestra el informe completo: acierto de nivel, sesgo de tamaño y viento, puntaje según cómo estuvo (para los cortes de nivel) y sesgo según la dirección del swell (para decidir si un spot necesita su propia tabla `swellQ`). Con 5 o más sesiones por spot y un sesgo claro, sugiere cambios concretos.

Las sesiones se registran el mismo día: el pronóstico de días pasados ya no está en la página. El repo es público, así que los issues de sesiones también lo son.

## Aviso

El tamaño en la rompiente, el nivel y la tabla sugerida son estimaciones propias.
