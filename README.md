# Monitor de compras estatales · Uruguay

Sigue automáticamente las compras del Estado uruguayo publicadas por ARCE en cuatro rubros:

1. **Residuos:** contenedores, camiones y equipos, recolección y barrido, transferencia, tratamiento y disposición final, residuos especiales.
2. **Luminarias LED / alumbrado público:** alumbrado público, luminarias y proyectores exteriores. No incluye lámparas ni tubos de interior.
3. **Telegestión / medición inteligente:** telegestión de alumbrado, telemedida, lectura remota, AMI. No incluye SCADA.
4. **Medidores** de agua, electricidad y gas.

Qué hace:

- **Cada 2 horas** baja las novedades de ARCE (llamados, aclaraciones, prórrogas, adjudicaciones).
- Guarda el **histórico desde 2018**: quién compró, quién ganó, a qué precio.
- Publica una **página web** con filtro por rubro (o subrubro), casilla **"Solo intendencias"**, adjudicaciones y precios, ranking de proveedores y organismos, y tu propio seguimiento.
- Manda un **mail** por cada novedad grande:
  - **Adjudicaciones:** las que superan **USD 100.000**. Los pesos se convierten con la cotización de `config/rubros.json`.
  - **Llamados:** ARCE no publica el presupuesto, así que se avisa según el tipo de procedimiento, que suele superar ese monto: licitación pública, licitación abreviada, expresiones de interés y compra por excepción.

Todo corre gratis en GitHub. No hace falta tener la computadora prendida.

---

## Instalación (una sola vez, unos 20 minutos)

### 1. Crear la cuenta
Entrá a <https://github.com>, tocá **Sign up** y creá la cuenta con tu mail. Ese mail es donde te van a llegar las alertas.

### 2. Crear el repositorio
1. Arriba a la derecha: **+** → **New repository**.
2. **Repository name:** `compras-uy`.
3. Marcá **Public**. Es obligatorio para que la página web sea gratis; los datos son públicos de ARCE igual.
4. Tocá **Create repository**.

### 3. Subir los archivos
1. Descomprimí el ZIP en tu computadora.
2. En la página del repositorio recién creado, tocá el link **uploading an existing file**.
3. Abrí la carpeta `compras-uy` descomprimida, seleccioná **todo su contenido** y arrastralo a la página. Tienen que quedar las carpetas `.github`, `config`, `docs`, `scripts`, `tests` y los archivos sueltos.
4. Abajo, tocá **Commit changes**.

> **Si la carpeta `.github` no aparece**, es porque Windows o Mac la oculta por empezar con punto. En ese caso:
> 1. Tocá **Add file → Create new file**.
> 2. En el nombre escribí `.github/workflows/actualizar.yml`.
> 3. Pegá el contenido de ese archivo y guardá.
> 4. Repetí lo mismo con `.github/workflows/historico.yml`.

### 4. Dar permisos
1. Dentro del repositorio: **Settings → Actions → General**.
2. Abajo de todo, en **Workflow permissions**, marcá **Read and write permissions** y guardá.

### 5. Activar la página web
1. **Settings → Pages**.
2. En **Source** elegí **GitHub Actions**.

### 6. Cargar el histórico
1. Pestaña **Actions**. Si pregunta, tocá **I understand… enable them**.
2. A la izquierda, elegí **Carga historica** → **Run workflow**.
3. Dejá `2018-2025` y tocá **Run workflow**. Tarda entre 15 y 40 minutos.
4. Cuando termine (tilde verde), corré de nuevo **Carga historica** con `2026`. El año en curso no tiene archivo anual todavía, así que se baja mes a mes y puede tardar 1–2 horas.

### 7. Listo
- En **Actions**, al abrir la última corrida de **Actualizar compras**, aparece el link de tu página. También está en **Settings → Pages**. Tiene la forma `https://TU-USUARIO.github.io/compras-uy/`. Guardala en favoritos o en la pantalla de inicio del celular.
- A partir de ahora se actualiza sola cada 2 horas.

---

## Uso de la página

| Pestaña | Para qué |
|---|---|
| **Llamados abiertos** | Lo que está recibiendo ofertas, ordenado por fecha de apertura, con los días que faltan. |
| **Todas las compras** | El buscador completo, con filtros por rubro, organismo y año. |
| **Adjudicaciones y precios** | Cada ítem adjudicado con proveedor, cantidad, precio unitario y total. Sirve para armar precios de referencia. |
| **Proveedores** | Ranking de competidores: cuántas adjudicaciones, a qué organismos y por cuánto. Tocá uno para ver todas sus compras. |
| **Organismos** | Quién compra más del rubro (intendencias, entes, etc.). |
| **Mi seguimiento** | Las compras que marcaste: para analizar, cotizando, presentada, ganada, perdida. |

- Tocá cualquier fila para ver el detalle: ítems, adjudicaciones, historial completo, link a ARCE y al pliego.
- El botón **Descargar Excel (CSV)** baja exactamente lo que estás viendo.
- **Mi seguimiento** y las notas se guardan en el navegador donde las cargás. No se comparten entre la PC y el celular.

## Estadísticas

La pestaña **Estadísticas** muestra gráficos que respetan todos los filtros de arriba (rubro, intendencias, monto, empresa, organismo, año):

- **Evolución anual** de montos o cantidad de compras, por rubro.
- **Montos por rubro específico.**
- **Principales compras** (elegí el año en el filtro de arriba). Tocá una barra para ver el detalle.
- **Principales proveedores** y **cruce proveedores × rubros** (mapa de calor).
- **Gasto por intendencia**, **ganadores según organismo** y **líder de cada intendencia**.
- **Tipo de procedimiento** y **estacionalidad** (mes del año).
- **Precios unitarios en el tiempo:** escribí un ítem (por ejemplo "contenedor 3200") y aparece la nube de precios con la mediana anual.
- **Vencimientos de contratos de servicios de residuos** (recolección, transferencia, tratamiento/disposición final), con adjudicatario, monto mensual y tiempo restante.

Los montos se pasan a dólares con el **promedio anual del año de cada adjudicación** (BCU para el dólar, INE para la UI, FRED para el euro). La tabla está en `config/rubros.json` → `cotizaciones_anuales`. 2026 es provisorio: actualizalo al cerrar el año.

### Vencimientos y carga manual

ARCE no publica la fecha de fin de los contratos. El plazo se calcula de dos formas:

- cuando el ítem viene en unidad **"mensual"**: inicio = adjudicación, fin = inicio + cantidad de meses, monto mensual = precio unitario;
- cuando el texto del llamado dice el plazo, por ejemplo "24 meses" o "dos años".

Para corregir o completar un dato, tocá **Editar / Completar**, o **+ Agregar contrato** si el contrato no está en ARCE. Se abre GitHub con los datos ya cargados y solo tenés que tocar **Create**. El dato se ve enseguida en ese navegador y, en la próxima actualización (máximo 2 horas), queda guardado en `docs/data/contratos_manual.json`, visible en cualquier dispositivo. El issue se cierra solo.

### Montos corregidos

Si un monto es inverosímil (más de USD 100 millones en un ítem, típicamente porque se cargó el total del lote como precio unitario), se toma el precio como total y se marca **"corregido"** en el detalle de la compra. El tope se cambia en `monto_maximo_creible_usd`.

## Alertas por mail

Cada novedad del rubro crea un "issue" en el repositorio y GitHub te manda un mail automáticamente. Se ven todas en la pestaña **Issues**; cerralas cuando ya las viste.

- Si no te llegan, revisá en <https://github.com/settings/notifications> que **Email** esté activado para "Participating, @mentions and custom" y "Watching".
- Para apagarlas, en `config/rubros.json` cambiá `"activas": true` por `false`.
- El monto mínimo (`monto_minimo_usd`), los procedimientos que disparan aviso de llamados y las cotizaciones (`cotizaciones_uyu`) también se cambian en `config/rubros.json`.

## Afinar qué entra en cada rubro

Las reglas están en `config/rubros.json`. Para editarlo, abrí el archivo en GitHub y tocá el lápiz.

- **`incluir`:** palabras o frases que hacen que un ítem entre en el rubro. Se comparan en minúsculas y sin tildes.
- **`excluir`:** frases que lo sacan. Por ejemplo, "placa compactadora" es maquinaria vial, no de residuos.
- **`codigos`:** códigos del catálogo de ARCE que entran siempre. En `docs/data/codigos.json` ves qué códigos aparecieron y cuántas veces, para sumarlos.
- Cada categoría tiene un `grupo`: residuos, alumbrado, telegestion o medidores.
- La categoría **"Otros con residuos (revisar)"** atrapa lo que menciona residuos pero no encaja en las demás. Sirve para descubrir cosas nuevas y no genera alertas.

Las reglas nuevas se aplican a lo que entra desde ese momento. Para reclasificar el pasado, corré otra vez **Carga historica**.

## Qué conviene saber

- **Fuente:** datos abiertos de ARCE en formato OCDS.
  - Feed RSS: `comprasestatales.gub.uy/ocds/rss`.
  - Histórico anual: Catálogo Nacional de Datos Abiertos.
- Los **montos** son los que publica ARCE (precio unitario × cantidad), separados por moneda. Algunas adjudicaciones no informan precio.
- El feed de ARCE muestra los últimos 500 movimientos, que son aproximadamente 1,5 días. Si el monitor estuvo parado más tiempo, corré **Carga historica** con el mes, por ejemplo `2026-11`, para completar el hueco.
- En repositorios públicos, GitHub pausa las tareas programadas después de 60 días sin actividad. Si pasa, te avisa por mail y se reactiva con un clic en **Actions**.

## Estructura

```
config/rubros.json      reglas de clasificación y alertas
scripts/ingesta.py      actualización periódica (RSS de ARCE)
scripts/historico.py    carga histórica (ZIP anuales + RSS mensual)
scripts/alertas.py      issues/mails
scripts/contratos.py    contratos cargados a mano (issues [contrato])
docs/index.html         la página web
docs/data/              datos publicados (compras.json, meta.json, codigos.json)
.github/workflows/      tareas programadas de GitHub
tests/                  pruebas locales con datos de ejemplo
```
