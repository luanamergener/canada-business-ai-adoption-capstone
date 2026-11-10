# Entrega de integración técnica — Fase 2

Se crearon cuatro PRs Draft, sin fusionar PRs ni modificar las ramas originales.
`codex/technical-closure` permanece en `c18a417fc50db690d8bca18fd6698b5824bdbcac`.
No se abrió un PR ómnibus contra `main`. La composición publicada
`codex/phase2-validation` sirve únicamente para validar el conjunto.

## Estado observado

`main`: `9efcff3374b11d88f21929f44495488a99d7c4ca`.
Los PRs existentes conservan sus historiales y gates:

| PR | Cabeza exacta | Base registrada |
| --- | --- | --- |
| [#25](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/25) | `d9ea55c0994234b9397c82545ed38ec0260937e8` | `main` |
| [#27](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/27) | `5bc89225dee82686b2623a54bd22cf4e77823423` | `main` |
| [#28](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/28) | `885221c66fa4d512af0228f54914f53f696ad0fd` | `feature/predictive-modeling` |

#25 y #27 todavía no incluyen diez commits actuales de main; su ancestro común
con main es `3c503f16c3bc0c41ac2abcf69a689667f7dc8818`. Las bases SHA históricas
registradas por GitHub no se confunden con la punta actual de la rama main.

## PRs nuevos y propiedad

| PR Draft | Base exacta | Commit de implementación probado | Propiedad |
| --- | --- | --- | --- |
| [#29](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/29) | #28, `885221c66fa4d512af0228f54914f53f696ad0fd` | `bc0dbc5cd550fbec6657a932c207dfccbebe3bb0` | Un workflow de CI sintético; reutiliza Task 1A |
| [#30](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/30) | #29, `bc0dbc5cd550fbec6657a932c207dfccbebe3bb0` | `6aa9f9e96334d61b290a42e742289ccc48f46828` | Hardening, pruebas y validación del paquete no aprobado |
| [#31](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/31) | #25, `d9ea55c0994234b9397c82545ed38ec0260937e8` | `fe9021fcefb0cb08c9ffa4a6968f12d97da1b5b1` | Verificación guardada, entorno fijado y perfiles explícitos |
| [#32](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/32) | #27, `5bc89225dee82686b2623a54bd22cf4e77823423` | `6822cdb09c2af856a8306f784ad0768645b8e6f8` | Procedencia, conciliación y registro de Fase 2 |

Los commits posteriores de #32 agregan únicamente este registro y evidencia.
Su cabeza completa se resuelve mediante el PR y figura en su descripción
actualizada; el SHA de implementación identifica de forma estable el código
que produjo las pruebas originales. No se inventa un SHA autorreferente para
el documento que lo contendría.

El mapa exhaustivo está en `docs/phase2_commit_ownership.json`: enumera commits
y archivos de #25/#27/#28, los diffs nuevos respecto de sus bases y la
distribución de los commits mixtos originales. Los commits mixtos de c18a417
no se cherry-pickearon completos. Las funciones `compare_rows`,
`reconcile_history` y `verify_nested` conservan sus AST; los dos módulos de
runtime temporal y sus pruebas transferidas conservan los bytes de c18a417.

El perfil `development` de #31 no supone que #27/#28 ya estén integrados.
El perfil `integrated` exige expresamente esos módulos y los PRs #30/#32;
si faltan, falla. No omite silenciosamente dependencias. El consumidor visual
actual de main se valida en la composición, no se duplica en el diff de #31.

## Pruebas ejecutadas y CI

| Cabeza aislada | Windows | Linux CI verificado |
| --- | --- | --- |
| #29 | 28 aprobadas, 0 omitidas | 28 aprobadas; audit-tests también verde |
| #30 | 37 aprobadas, 0 omitidas | 33 sintéticas + 4 de metadatos; audit-tests verde |
| #31 | 188 aprobadas, 3 omitidas, de 191 | 189 aprobadas, 2 omitidas, de 191; verificaciones guardadas y CI sintético adicional verdes |
| #32, código | 77 aprobadas, 0 omitidas | 77 aprobadas; conciliación guardada y audit-tests verdes |
| Composición | 288 aprobadas, 3 omitidas, de 291 | 289 aprobadas, 2 omitidas, de 291 |

Las dos omisiones comunes requieren referencias externas de desarrollo de un
test legado; Windows añade una omisión por permiso para crear symlinks. No
se cuentan como aprobadas. La validación canónica de siete entradas sí se
ejecutó. El entorno virtual local fijado se reutilizó; los runners Linux
instalaron las dependencias en sus entornos limpios. No se afirma una nueva
instalación local en esta fase.

Las referencias exactas de jobs, comandos, conteos y hashes están en
`outputs/validation/phase2/ci_verified_counts.json` y los registros por cabeza.
Los logs conservan sus SHA-256. El CI anterior del candidato c18a417 no se usó
como sustituto de estas pruebas aisladas.

## Composición comprobada y orden recomendado

La composición de código se produjo en
`af95225bafea3bbaffd35c522104e8319c067252`, con el orden:

1. #25.
2. #27.
3. #32.
4. #31.
5. #28.
6. #29.
7. #30.

Es un orden propuesto para revisión e integración futura, no merges ejecutados
en GitHub. El registro `integration_sequence.json` conserva cada entrada y
commit local resultante. Los conflictos fueron exclusivamente reglas aditivas
de `.gitattributes`; se conservaron ambos lados. Ningún archivo congelado fue
reescrito para resolverlos. Los commits de registro posteriores se incorporan
sin cambiar código; la composición final se vuelve a comprobar en CI.

Antes de retargetear cada PR tras sus dependencias: refrescar referencias,
verificar base/cabeza, comprobar que la dependencia es ancestro del destino,
inspeccionar el diff exacto y repetir checks. Si un squash/rebase rompe esa
ascendencia, detener el retarget y preparar una rama nueva con cambios propios
revisados. No hacer force-push ni reescribir historiales compartidos. En esta
fase no se retargeteó ningún PR.

Los PRs #32, #31, #28, #29 y #30 se retargetearían individualmente a main
únicamente después de integrar sus respectivas bases (#27, #25, #25, #28 y
#29). No deben fusionarse accidentalmente en la rama feature que hoy sirve
de base. `retarget_ancestry_proof.json` verifica esos ancestros en cada árbol
local simulado; no presume que una futura estrategia de merge los conservará.

Después de los merges autorizados, ejecutar en el destino real, con salidas
nuevas externas al checkout:

```text
python -B scripts/run_closure_tests.py --profile integrated --output-dir ../target-tests
python -B -m src.main verify-closure --profile integrated --output-dir ../target-artifacts
```

Los checks de un perfil development no sustituyen esta verificación integrada.
Ningún workstream se considera CLOSED antes de revisión independiente, merge
y esta comprobación del destino.

## Bloqueos y preparación de Fase 3

El candidato permite revisión analítica independiente del desarrollo 2024–2025.
Todavía no es una liberación integrada en main. Permanecen pendientes:

- Revisión independiente de #29–#32 y decisiones sobre todos los merges.
  Las contribuciones de fervera no cuentan como aprobación independiente.
- Decidir el handoff legado de metadatos actual/planned de tres ciclos:
  proporcionar entradas revisadas sin valores protegidos o retirar expresamente
  ese criterio. `outputs/validation/us03_us04/fernando_reconciliation.json`
  continúa pendiente; Q2 2024–2025 no reemplaza ese contrato.
- Resolver con el propietario la discrepancia de #28 entre su estado ready y
  su descripción de mantener Draft. No se modificó su estado ni sus gates.
- Para cualquier evaluación temporal: aceptación de roles/custodia, atestación
  del mapping privado y elegibilidad, evidencia del runtime real, signoff
  independiente W1-02 y cuatro decisiones de freeze sobre el mismo paquete.
- Autorizar por separado PREDICT_ONLY y SCORE_ONCE. El paquete candidato
  `12d13c1789c5c04f2bb81892d0c05d19610b0537820c31a74a673f0b11a5c040`
  sigue no aprobado; CI y hashes no otorgan consentimiento.

La Fase 3 debe validar poblaciones anuales frente a pareadas, A-D frente a A-E,
unidades, R² explicativo frente a desempeño fuera de muestra, limitaciones de
datos agregados y correspondencia entre afirmaciones y evidencia. No debe
inferir causalidad, tasas nacionales ponderadas, significancia del diseño de
encuesta ni validación temporal de los resultados de desarrollo.

Se preservaron los 93 hashes guardados y ambos paquetes de referencia. No se
accedió a outcomes protegidos de 2026 ni se ejecutó predicción/scoring real.
No se afirma reconstrucción completa desde archivos raw, autenticación del
vintage histórico, reproducción raw de Q3 ni aislamiento operativo verificado.
El informe académico y Tableau permanecen como entregables del grupo.
