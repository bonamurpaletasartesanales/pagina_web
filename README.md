# Bonamûr - Historias de Amor | Sitio Web

Estructura completa para la web de **Bonamûr** basada en el diseño de inicio (*"Convertimos postres en paleta"*).

---

## 📁 Estructura del Proyecto

```text
LeBonAmur/
├── index.html                  # Estructura semántica en HTML5
├── assets/
│   ├── css/
│   │   └── styles.css          # Estilos modernos, paleta de colores y responsive
│   ├── js/
│   │   └── app.js              # Menú móvil, filtros de sabores, formulario y WhatsApp
│   └── images/
│       ├── logo.png            # Logo de la marca (extraído con fondo transparente)
│       ├── logo@2x.png         # Logo en alta resolución (para pantallas retina)
│       ├── hero_clean.jpg      # Foto de las paletas para la sección principal
│       └── original_reference.jpg # Imagen de referencia original
```

---

## 🖼️ Cómo Reemplazar las Imágenes

1. **Logo del Header:**
   - Ubicación: `assets/images/logo.png`
   - O edita en [index.html](file:///c:/Users/Juan%20camilo%20pati%C3%B1o/Desktop/LeBonAmur/index.html#L26) la etiqueta `<img>` con id `logoImg`.

2. **Imagen Principal del Banner (Hero):**
   - Ubicación: `assets/images/hero_clean.jpg`
   - O edita en [index.html](file:///c:/Users/Juan%20camilo%20pati%C3%B1o/Desktop/LeBonAmur/index.html#L79) la etiqueta `<img>` con id `heroImage`.

3. **Fotos de los Productos / Sabores:**
   - En la sección `#productos`, dentro de cada `<article class="product-card">`, encontrarás un bloque `.product-placeholder-img`. Puedes reemplazar ese `div` por una etiqueta `<img src="assets/images/tu-sabor.jpg" alt="...">`.

---

## 🚀 Cómo Abrir el Sitio

Solo abre el archivo [index.html](file:///c:/Users/Juan%20camilo%20pati%C3%B1o/Desktop/LeBonAmur/index.html) directamente en tu navegador (doble clic o clic derecho > Abrir con Chrome/Edge).
