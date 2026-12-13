// =========================================
// MADUKA HUB - MAIN JAVASCRIPT
// =========================================

function initializeMadukaHub() {

    // 1. JavaScript enabled
    document.documentElement.classList.add('js');


    // 2. Reveal animations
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


    // 3. PUBLIC MOBILE NAVIGATION
    const publicMenuBtn = document.getElementById('public-menu-btn');
    const publicMobileMenu = document.getElementById('public-mobile-menu');

    if (publicMenuBtn && publicMobileMenu) {

        publicMenuBtn.addEventListener('click', function (event) {

            event.preventDefault();
            event.stopPropagation();

            const isOpen =
                publicMenuBtn.getAttribute('aria-expanded') === 'true';

            publicMobileMenu.classList.toggle('hidden', isOpen);

            publicMenuBtn.setAttribute(
                'aria-expanded',
                String(!isOpen)
            );

        });

        publicMobileMenu.querySelectorAll('a').forEach((link) => {

            link.addEventListener('click', () => {
                publicMobileMenu.classList.add('hidden');
                publicMenuBtn.setAttribute('aria-expanded', 'false');
            });

        });

        window.addEventListener('resize', () => {
            if (window.innerWidth >= 1280) {
                publicMobileMenu.classList.add('hidden');
                publicMenuBtn.setAttribute('aria-expanded', 'false');
            }
        });

    }


    // 4. DASHBOARD MOBILE SIDEBAR
    const dashboardMenuBtn = document.getElementById('menu-btn');
    const dashboardMobileMenu = document.getElementById('mobile-menu');

    if (dashboardMenuBtn && dashboardMobileMenu) {

        dashboardMenuBtn.addEventListener('click', function (event) {

            event.preventDefault();
            event.stopPropagation();

            const isOpen =
                dashboardMenuBtn.getAttribute('aria-expanded') === 'true';

            dashboardMobileMenu.classList.toggle('hidden', isOpen);

            dashboardMenuBtn.setAttribute(
                'aria-expanded',
                String(!isOpen)
            );

        });

        // Close sidebar after selecting a link on mobile
        dashboardMobileMenu.querySelectorAll('a').forEach((link) => {

            link.addEventListener('click', () => {

                if (window.innerWidth < 768) {
                    dashboardMobileMenu.classList.add('hidden');
                    dashboardMenuBtn.setAttribute('aria-expanded', 'false');
                }

            });

        });

        // Ensure correct sidebar visibility when resizing
        function updateDashboardMenu() {

            if (window.innerWidth >= 768) {
                dashboardMobileMenu.classList.remove('hidden');
                dashboardMenuBtn.setAttribute('aria-expanded', 'false');
            } else {
                dashboardMobileMenu.classList.add('hidden');
                dashboardMenuBtn.setAttribute('aria-expanded', 'false');
            }

        }

        updateDashboardMenu();

        window.addEventListener('resize', updateDashboardMenu);

    }


    // 5. PUBLIC ACCOUNT DROPDOWN
    const publicAccountBtn = document.getElementById('public-account-btn');
    const publicAccountDropdown = document.getElementById('public-account-dropdown');

    if (publicAccountBtn && publicAccountDropdown) {

        publicAccountBtn.addEventListener('click', function (event) {

            event.stopPropagation();

            const isOpen =
                publicAccountBtn.getAttribute('aria-expanded') === 'true';

            publicAccountDropdown.classList.toggle('hidden', isOpen);

            publicAccountBtn.setAttribute(
                'aria-expanded',
                String(!isOpen)
            );

        });

    }


    // 6. DASHBOARD ACCOUNT DROPDOWN
    const dashboardAccountBtn = document.getElementById('account-menu-btn');
    const dashboardAccountDropdown = document.getElementById('account-dropdown');

    if (dashboardAccountBtn && dashboardAccountDropdown) {

        dashboardAccountBtn.addEventListener('click', function (event) {

            event.stopPropagation();

            const isOpen =
                dashboardAccountBtn.getAttribute('aria-expanded') === 'true';

            dashboardAccountDropdown.classList.toggle('hidden', isOpen);

            dashboardAccountBtn.setAttribute(
                'aria-expanded',
                String(!isOpen)
            );

        });

    }


    // 7. CLOSE ACCOUNT DROPDOWNS
    document.addEventListener('click', function (event) {

        const dropdowns = [
            {
                button: publicAccountBtn,
                dropdown: publicAccountDropdown
            },
            {
                button: dashboardAccountBtn,
                dropdown: dashboardAccountDropdown
            }
        ];

        dropdowns.forEach(({ button, dropdown }) => {

            if (!button || !dropdown) return;

            if (
                !button.contains(event.target) &&
                !dropdown.contains(event.target)
            ) {
                dropdown.classList.add('hidden');
                button.setAttribute('aria-expanded', 'false');
            }

        });

    });


    // 8. CLOSE MENUS WITH ESCAPE
    document.addEventListener('keydown', function (event) {

        if (event.key !== 'Escape') return;

        [
            [publicAccountBtn, publicAccountDropdown],
            [dashboardAccountBtn, dashboardAccountDropdown]
        ].forEach(([button, dropdown]) => {

            if (!button || !dropdown) return;

            dropdown.classList.add('hidden');
            button.setAttribute('aria-expanded', 'false');

        });

        if (publicMobileMenu && publicMenuBtn) {
            publicMobileMenu.classList.add('hidden');
            publicMenuBtn.setAttribute('aria-expanded', 'false');
        }

        if (dashboardMobileMenu && dashboardMenuBtn) {
            dashboardMobileMenu.classList.add('hidden');
            dashboardMenuBtn.setAttribute('aria-expanded', 'false');
        }

    });


    // 9. NAVBAR SHADOW
    const header = document.getElementById('site-header');

    if (header) {

        const onScroll = () => {
            header.classList.toggle('shadow-lg', window.scrollY > 10);
        };

        window.addEventListener('scroll', onScroll, { passive: true });

        onScroll();

    }


    // 10. SHOW / HIDE PASSWORD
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


    // 11. PRODUCT CATEGORY FILTERING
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

        button.classList.remove(
            'bg-white',
            'text-charcoal',
            'border',
            'border-gray-200'
        );

        button.classList.add('bg-brand', 'text-white');

        button.setAttribute('aria-pressed', 'true');

        productCards.forEach((card) => {

            const matches =
                selectedCategory === 'all' ||
                card.dataset.category === selectedCategory;

            card.classList.toggle('hidden', !matches);

            if (matches) visibleProducts++;

        });

        if (noProductsMessage) {

            noProductsMessage.classList.toggle(
                'hidden',
                visibleProducts > 0
            );

        }

    });

}


// =========================================
// INITIALIZATION
// =========================================

if (document.readyState === 'loading') {

    document.addEventListener(
        'DOMContentLoaded',
        initializeMadukaHub
    );

} else {

    initializeMadukaHub();

}