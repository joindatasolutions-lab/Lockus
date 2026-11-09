# Modelo de costos mensual

Los volúmenes y tokens son ilustrativos; deben validarse con el consumo real.
Cada consulta usa 3000 tokens de entrada no cacheados, 1000 cacheados y 400
de salida. La fórmula es consultas × (3000 × 1.00 + 1000 × 0.05 +
400 × 5.00) / 1000000 USD. Tarifas OpenAI verificadas el 2026-10-27:
https://developers.openai.com/api/docs/pricing. El modelo se identifica en
`src/lockus/ops/scenarios.json`.

La memoria conversacional sube los tokens de entrada por consulta; conviene medir
el promedio real de `ejecuciones_ia.tokens_entrada` tras desplegar.

| Escenario | Consultas | Entrada | Cache | Salida | IA USD |
|---|---:|---:|---:|---:|---:|
| 0.1x | 2000 | 3000 | 1000 | 400 | 10.10 |
| 1x | 20000 | 3000 | 1000 | 400 | 101.00 |
| 10x | 200000 | 3000 | 1000 | 400 | 1010.00 |

WhatsApp: 112500 / 1125000 / 11250000 mensajes al mes. La distribución por
categoría debe medirse; marketing, utility, authentication y service permanecen
`pending_official_rate` para México. El super_admin debe cargar la tarifa oficial
desde https://developers.facebook.com/docs/whatsapp/pricing/ (referencia del
2026-10-27). No hay total mensual confiable hasta contar con esas tarifas.

Cloud SQL única, sin HA: costo **UNVERIFIED, indicativo — validar en la calculadora**.
El cómputo se cobra mientras esté encendida; apagada siguen cobrando almacenamiento
e IP. Cloud Run, Pub/Sub, Scheduler, Secret Manager y Logging: **indicativo —
validar en la calculadora** de Google Cloud con el uso y región reales.
