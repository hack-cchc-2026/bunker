# Caja y contratos | Primera etapa

Desde la raíz, sin credenciales ni cambios en la demo, ejecutar

```sh
python3 motor/plazos.py --pactado 30 --hasta 90 | python3 -m json.tool
python3 motor/plazos.py --rol contratista | python3 -m json.tool
python3 -m unittest discover -s motor
```

## Sensibilidad mensual

El plazo pactado debe coincidir con el ya incluido en el flujo original. Cambiar ese argumento solo cambia la referencia del atraso. Para cada plazo total entero se desplazan los estados de pago y las retenciones futuras según el motor vigente (30 días por mes, reparto proporcional). Validar la cláusula de liberación de retenciones antes de aplicar a una obra. Se mantienen los costos y se omiten los intereses adicionales de financiar la brecha.

En el Edificio T3 ficticio, con base de 30 días, la constructora cruza a saldo mensual negativo a 57 días y el contratista a 42. A 75 días faltan como máximo $314,9 y $62,2 millones respectivamente. Son pruebas independientes. No sumar las brechas ni inferir transmisión automática. Un resultado nulo significa que no se encontró déficit en el rango y con el redondeo del motor. Ningún plazo garantiza liquidez diaria.

## Entrada diaria para un futuro conector de solo lectura

Finanzas es responsable del cierre. Un adaptador con permiso por cuenta deberá validar acceso, integridad, fecha de extracción y conciliación antes de invocar desde_fuentes. No hay conexiones reales ni ejecución programada en este módulo. El ejemplo se ejecuta desde la raíz.

```sh
PYTHONPATH=motor python3 - <<'PY'
from plazos import desde_fuentes
base = dict(cuenta="demo", corte="2026-12-01", moneda="CLP")
banco = dict(base, saldo_disponible_clp=100000000)
erp = dict(base, documentos=[
    dict(id="p1", sentido="egreso", total_clp=150000000, liquidado_clp=0,
         fecha_prevista="2026-12-05"),
    dict(id="c1", sentido="ingreso", total_clp=200000000, liquidado_clp=80000000,
         fecha_prevista="2026-12-20")])
r = desde_fuentes(banco, erp, "2026-12-31")
print(r["primer_deficit"], r["brecha_clp"], r["saldo_final_clp"])
PY
```

Resultado esperado en pesos enteros del ejemplo ficticio, 2026-12-05, 50000000 y 70000000. El saldo disponible ya incorpora lo liquidado. La función consume los saldos pendientes consolidados por documento o cuota, con ID único y fechas ISO. El corte corresponde al cierre local y el horizonte incluye el último día. Se compensan los movimientos de un mismo día. Quedan fuera los faltantes intradía. No duplicar una cuenta compartida entre obras. Un vencido sin fecha futura requiere revisión humana.

## Orden de desarrollo acordado

1. Sensibilidad de plazos y caja diaria con entradas normalizadas. Implementado localmente.
2. Registrar escenarios y resultados por versión, fuente, obra y fecha. Probar anticipos, retenciones y costo del crédito. Validar con Finanzas si los días se cuentan desde presentación, aprobación o factura y si son hábiles o corridos. Extraer del contrato cláusula, hito y respaldo. Conservar fecha contractual y prevista por separado.
3. Simular con Montecarlo escenarios conjuntos de pagos y costos. Comparar medidas correctivas con las mismas trayectorias y seguir cada obligación entre pagador y receptor. Distinguir supuestos de probabilidades calibradas.
4. Estimar transiciones de pago y duración con historial de pendientes y liquidados. Comparar con el plazo contractual y la mediana por mandante. Evaluar por fecha de corte y obra fuera de muestra, error en días y pesos, calibración, alertas falsas y anticipación.
5. Incorporar inventario, reservas, promesas, desistimientos y escrituras. Versionar índices de mercado por fecha de publicación y moneda. Evaluar sensibilidad antes de ajustar modelos macroeconómicos.
6. Integrar con el agente una vez revisado. Finanzas aprueba correcciones y compromisos. Si faltan permisos o una fuente está vencida, indicar cobertura incompleta y evitar recomendaciones automáticas.
