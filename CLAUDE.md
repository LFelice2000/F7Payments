# F7Payments

Proyecto Django.

## Front (templates)

- La app se usa en **móviles**: todo debe ser responsive y mobile-first (diseña para ~360px de ancho y escala hacia arriba). Respeta las zonas seguras (`env(safe-area-inset-*)`) en elementos fijos.
- **Fondo verde** en toda la app (`--color-fondo` en `front/static/front/css/base.css`); el contenido va en tarjetas blancas.
- **Iconos en botones siempre centrados:** usa SVG inline (nunca caracteres como `+` o `×`) dentro de un elemento con la clase `btn-icono`.
- Estilos globales y variables en `base.css`; estilos de cada pantalla en su propio CSS.

## Git

- **Push manual:** nunca hagas `git push`. Los push los hace siempre el usuario a mano. Haz solo commits locales y avisa de que quedan pendientes de subir.
- **Formato de commit:** `[tipo] descripción`, donde `tipo` es `bugFix` o `Feature`.
  - `[bugFix] Corrige el cálculo del total con descuentos`
  - `[Feature] Añade endpoint de reembolsos`
- **Commits manuales:** nunca hagas `git commit`. Los commits los hace siempre el usuario a mano para verificar el mensaje. Al terminar un cambio, propón el mensaje de commit (con el formato de arriba) y la lista de archivos que debería incluir.
