
// =========================================
// MADUKA HUB - MAIN JAVASCRIPT
// =========================================

function initializeMadukaHub() {

    // 1. Tell the page JavaScript is running
    document.documentElement.classList.add('js');


    // 2. Fade-up animation on scroll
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

        revealItems.forEach((el) => {
            el.classList.add('is-visible');
        });

    }


    // 3. Mobile menu
    const menuBtn = document.getElementById('menu-btn');
    const mobileMenu = document.getElementById('mobile-menu');

    if (menuBtn && mobileMenu) {

        menuBtn.addEventListener('click', () => {

            const isOpen = menuBtn.getAttribute('aria-expanded') === 'true';

            if (isOpen) {
                mobileMenu.classList.add('hidden');
                menuBtn.setAttribute('aria-expanded', 'false');
            } else {
                mobileMenu.classList.remove('hidden');
                menuBtn.setAttribute('aria-expanded', 'true');
            }

        });

    }


    // 4. Navbar shadow after scrolling
    const header = document.getElementById('site-header');

    if (header) {

        const onScroll = () => {
            header.classList.toggle('shadow-lg', window.scrollY > 10);
        };

        window.addEventListener('scroll', onScroll, { passive: true });

        onScroll();

    }


    // 5. Show / hide password buttons
    document.querySelectorAll('[data-toggle-password]').forEach((button) => {

        button.addEventListener('click', () => {

            const input = document.getElementById(
                button.dataset.togglePassword
            );

            if (!input) return;

            const show = input.type === 'password';

            input.type = show ? 'text' : 'password';

            button.textContent = show ? 'Hide' : 'Show';

            button.setAttribute(
                'aria-label',
                show ? 'Hide password' : 'Show password'
            );

        });

    });


    // 6. Product category filtering
    document.addEventListener('click', (event) => {

        const button = event.target.closest('[data-category-filter]');

        if (!button) return;

        const filterContainer = button.closest('#product-category-filters');

        if (!filterContainer) return;

        const selectedCategory = button.dataset.categoryFilter;

        const productCards = document.querySelectorAll('.product-card');

        const noProductsMessage = document.getElementById(
            'no-products-message'
        );

        let visibleProducts = 0;


        // Update category button styles
        filterContainer.querySelectorAll('[data-category-filter]').forEach((btn) => {

            btn.classList.remove('bg-brand', 'text-white');

            btn.classList.add(
                'bg-white',
                'text-charcoal',
                'border',
                'border-gray-200'
            );

            btn.setAttribute('aria-pressed', 'false');

        });


        // Highlight selected button
        button.classList.remove(
            'bg-white',
            'text-charcoal',
            'border',
            'border-gray-200'
        );

        button.classList.add('bg-brand', 'text-white');

        button.setAttribute('aria-pressed', 'true');


        // Filter product cards
        productCards.forEach((card) => {

            const productCategory = card.dataset.category;

            const matches =
                selectedCategory === 'all' ||
                productCategory === selectedCategory;

            card.classList.toggle('hidden', !matches);

            if (matches) {
                visibleProducts++;
            }

        });


        // Show empty message if no products match
        if (noProductsMessage) {

            noProductsMessage.classList.toggle(
                'hidden',
                visibleProducts > 0
            );

        }

    });

}


// =========================================
// 7. INITIALIZE AFTER HTML IS AVAILABLE
// =========================================

if (document.readyState === 'loading') {

    document.addEventListener(
        'DOMContentLoaded',
        initializeMadukaHub
    );

} else {

    initializeMadukaHub();

}
