/**
 * BONAMÛR - HISTORIAS DE AMOR
 * Funcionalidad interactiva del Header, Menú Móvil y Carrusel Infinito Bidireccional
 */

document.addEventListener('DOMContentLoaded', () => {
  // ============================================
  // 1. Header y Menú Móvil
  // ============================================
  const mobileToggle = document.getElementById('mobileToggle');
  const mobileMenu = document.getElementById('mobileMenu');
  const mobileLinks = document.querySelectorAll('.mobile-link, .mobile-contact-btn');

  if (mobileToggle && mobileMenu) {
    mobileToggle.addEventListener('click', () => {
      mobileToggle.classList.toggle('active');
      mobileMenu.classList.toggle('open');
    });

    mobileLinks.forEach(link => {
      link.addEventListener('click', () => {
        mobileToggle.classList.remove('active');
        mobileMenu.classList.remove('open');
      });
    });
  }

  // ============================================
  // 2. Carrusel Infinito Bidireccional (Izquierda y Derecha)
  // ============================================
  const viewport = document.getElementById('carouselViewport');
  const prevBtn = document.getElementById('prevBtn');
  const nextBtn = document.getElementById('nextBtn');

  if (viewport && prevBtn && nextBtn) {
    const ITEMS_PER_SET = 5; // 5 sabores únicos: Selva Negra, Queso, Piña, Frutos Rojos, Lulada

    // Calcula con precisión el paso entre tarjetas y el ancho exacto de un set de 5 sabores
    const getMetrics = () => {
      const items = viewport.querySelectorAll('.carousel-item');
      if (items.length >= 6) {
        const step = items[1].offsetLeft - items[0].offsetLeft;
        const setWidth = items[ITEMS_PER_SET].offsetLeft - items[0].offsetLeft;
        return { step, setWidth };
      }
      return { step: 232, setWidth: 1160 };
    };

    let isAdjusting = false;
    let autoPlayTimer = null;
    let boundaryDebounce = null;

    // Inicializa la posición en el Set 3 (scrollLeft = 2 * setWidth) para tener buffer generoso a ambos lados
    const initializePosition = () => {
      const { setWidth } = getMetrics();
      if (setWidth > 0) {
        viewport.style.scrollBehavior = 'auto';
        viewport.scrollLeft = setWidth * 2;
        requestAnimationFrame(() => {
          viewport.style.scrollBehavior = 'smooth';
        });
      }
    };

    // Reajuste instantáneo e imperceptible al cruzar los umbrales seguros
    const checkInfiniteLoop = () => {
      if (isAdjusting) return;
      const { setWidth } = getMetrics();
      if (!setWidth) return;

      // Hacia la DERECHA: Si entra al Set 4 o más allá, salta 1 set atrás de forma imperceptible
      if (viewport.scrollLeft >= setWidth * 3) {
        isAdjusting = true;
        viewport.style.scrollBehavior = 'auto'; // Salto silencioso sin animación
        viewport.scrollLeft -= setWidth;
        viewport.offsetHeight;                  // Forzar reflow sincrónico
        viewport.style.scrollBehavior = 'smooth';
        isAdjusting = false;
      }
      // Hacia la IZQUIERDA: Si baja del Set 2, salta 1 set adelante de forma imperceptible
      else if (viewport.scrollLeft <= setWidth) {
        isAdjusting = true;
        viewport.style.scrollBehavior = 'auto';
        viewport.scrollLeft += setWidth;
        viewport.offsetHeight;
        viewport.style.scrollBehavior = 'smooth';
        isAdjusting = false;
      }
    };

    // Monitoreo de límites al hacer scroll
    viewport.addEventListener('scroll', () => {
      clearTimeout(boundaryDebounce);
      boundaryDebounce = setTimeout(checkInfiniteLoop, 60);
    });
    viewport.addEventListener('scrollend', checkInfiniteLoop);

    // Desplazamiento hacia la DERECHA (Next)
    const scrollNext = () => {
      checkInfiniteLoop();
      const { step } = getMetrics();
      viewport.scrollBy({ left: step, behavior: 'smooth' });
    };

    // Desplazamiento hacia la IZQUIERDA (Prev)
    const scrollPrev = () => {
      checkInfiniteLoop();
      const { step } = getMetrics();
      viewport.scrollBy({ left: -step, behavior: 'smooth' });
    };

    // Temporizador automático de 8 segundos hacia adelante
    const startAutoPlay = () => {
      stopAutoPlay();
      autoPlayTimer = setInterval(scrollNext, 8000);
    };

    const stopAutoPlay = () => {
      if (autoPlayTimer) {
        clearInterval(autoPlayTimer);
        autoPlayTimer = null;
      }
    };

    // Eventos de flechas
    nextBtn.addEventListener('click', () => {
      scrollNext();
      startAutoPlay(); // Reinicia el temporizador de 8s tras la acción del usuario
    });

    prevBtn.addEventListener('click', () => {
      scrollPrev();
      startAutoPlay();
    });

    // Pausar si el usuario pasa el mouse o toca en pantalla táctil
    viewport.addEventListener('mouseenter', stopAutoPlay);
    viewport.addEventListener('mouseleave', startAutoPlay);
    viewport.addEventListener('touchstart', stopAutoPlay, { passive: true });
    viewport.addEventListener('touchend', startAutoPlay, { passive: true });

    // Montaje inicial
    setTimeout(initializePosition, 40);
    window.addEventListener('resize', initializePosition);
    startAutoPlay();
  }
});
