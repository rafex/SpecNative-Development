+++
doctype = "convention"
id = "CONV-0001"
title = "No duplicar código: reutilizar, o crear el mecanismo para compartirlo"
status = "active"
created_at = "2026-12-16"
related_architecture = []
related_decisions = []
tags = ["concern/reuse", "workflow/implementation"]
+++

# CONV-0001 - No duplicar código: reutilizar, o crear el mecanismo para compartirlo

## Justificación

Cada copia de código es doble mantenimiento, deriva silenciosa y un lugar más donde corregir los mismos errores. Un fork o una copia pegada funciona el día que se hace y diverge después, sin que nada avise.

## Regla

1. Antes de escribir una función o constante, buscarla en el repositorio y en los repositorios hermanos. Si existe, se reutiliza.
2. Está prohibido copiar y pegar código entre módulos o repositorios, y mantener un fork de un archivo.
3. Si el código vive en otro repositorio, se comparte con un mecanismo explícito, en este orden de preferencia: (a) un paquete importable con versión fijada; (b) un artefacto de release fijado por tag y verificado con una suma de comprobación, obtenido en el build y no versionado en git. Nunca una copia editada a mano.
4. Si todavía no existe ese mecanismo, se crea antes que la funcionalidad que lo necesita, como tarea propia y con la decisión registrada con log_decision.
5. Única excepción: un archivo que se publica suelto y debe ser autónomo puede repetir un valor mínimo (una constante, nunca lógica), con un comentario que lo explique y una prueba que falle si las copias divergen.
6. Al cerrar una tarea y al revisar contra la spec se comprueba que no se añadió duplicación; el criterio de cierre debe poder demostrarlo.

## Consecuencias

Los cambios que tocan código compartido se hacen una sola vez, en su origen, y los consumidores lo reciben por el mecanismo de compartición. A cambio, hay que invertir en ese mecanismo y liberar el origen antes de actualizar al consumidor. Un build puede fallar si la versión fijada no existe, lo que es preferible a divergir en silencio.
