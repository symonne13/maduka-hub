// 1. Tell the page that JavaScript is running. Only now do .reveal elements hide.
document.documentElement.classList.add('js');

// 2. Fade-up on scroll (done first, so nothing can block it)
const revealItems = document.querySelectorAll('.reveal');
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1 });
  revealItems.forEach((el) => observer.observe(el));
} else {
  revealItems.forEach((el) => el.classList.add('is-visible'));
}

// 3. Mobile menu
const menuBtn = document.getElementById('menu-btn');
const mobileMenu = document.getElementById('mobile-menu');
if (menuBtn && mobileMenu) {
  menuBtn.addEventListener('click', () => {
    const isOpen = mobileMenu.classList.toggle('hidden') === false;
    mobileMenu.classList.toggle('flex', isOpen);
    menuBtn.setAttribute('aria-expanded', isOpen);
  });
}

// 4. Navbar shadow after scrolling
const header = document.getElementById('site-header');
if (header) {
  const onScroll = () => header.classList.toggle('shadow-lg', window.scrollY > 10);
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
}

// 5. Show / hide password buttons
document.querySelectorAll('[data-toggle-password]').forEach((button) => {
  button.addEventListener('click', () => {
    const input = document.getElementById(button.dataset.togglePassword);
    if (!input) return;
    const show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    button.textContent = show ? 'Hide' : 'Show';
    button.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
  });
});


/* =========================================
   MADUKA HUB - PRODUCT CATEGORY FILTERS
========================================= */

document.addEventListener('DOMContentLoaded', function () {

    const filterContainer = document.getElementById(
        'product-category-filters'
    );

    const productCards = document.querySelectorAll('.product-card');

    const noProductsMessage = document.getElementById(
        'no-products-message'
    );

    if (!filterContainer || !productCards.length) {
        return;
    }

    const filterButtons = filterContainer.querySelectorAll(
        '[data-category-filter]'
    );

    filterButtons.forEach(function (button) {

        button.addEventListener('click', function () {

            const selectedCategory = this.dataset.categoryFilter;

            let visibleProducts = 0;

            // Update active button
            filterButtons.forEach(function (btn) {

                btn.classList.remove(
                    'bg-brand',
                    'text-white'
                );

                btn.classList.add(
                    'bg-white',
                    'text-charcoal',
                    'border',
                    'border-gray-200'
                );

                btn.setAttribute('aria-pressed', 'false');

            });

            this.classList.remove(
                'bg-white',
                'text-charcoal',
                'border',
                'border-gray-200'
            );

            this.classList.add(
                'bg-brand',
                'text-white'
            );

            this.setAttribute('aria-pressed', 'true');

            // Filter products
            productCards.forEach(function (card) {

                const productCategory = card.dataset.category;

                const matches =
                    selectedCategory === 'all' ||
                    productCategory === selectedCategory;

                card.classList.toggle('hidden', !matches);

                if (matches) {
                    visibleProducts++;
                }

            });

            // Show message when category has no products
            if (noProductsMessage) {
                noProductsMessage.classList.toggle(
                    'hidden',
                    visibleProducts > 0
                );
            }

        });

    });

});
