import './bootstrap';

const catalog = {
    'avocado-toast': {
        name: 'Garden avocado toast',
        price: 12,
        image: 'https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80',
    },
    'morning-bowl': {
        name: 'Sunday morning bowl',
        price: 15,
        image: 'https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80',
    },
    'golden-sandwich': {
        name: 'Golden hour sandwich',
        price: 14,
        image: 'https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80',
    },
    'honey-latte': {
        name: 'Honey oat latte',
        price: 6,
        image: 'https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=800&q=80',
    },
    'garden-matcha': {
        name: 'Garden matcha',
        price: 7,
        image: 'https://images.unsplash.com/photo-1517701604599-bb29b565090c?auto=format&fit=crop&w=800&q=80',
    },
    croissant: {
        name: 'Butter cloud croissant',
        price: 5,
        image: 'https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=800&q=80',
    },
};

const storageKey = 'morrow-cafe-cart';

function readCart() {
    const stored = localStorage.getItem(storageKey);

    if (!stored) {
        return {};
    }

    try {
        const parsed = JSON.parse(stored);

        if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
            return {};
        }

        return Object.fromEntries(
            Object.entries(parsed).filter(([id, quantity]) =>
                Object.hasOwn(catalog, id) && Number.isInteger(quantity) && quantity > 0,
            ),
        );
    } catch (error) {
        if (error instanceof SyntaxError) {
            return {};
        }

        throw error;
    }
}

let cart = readCart();

function saveCart() {
    localStorage.setItem(storageKey, JSON.stringify(cart));
}

function itemCount() {
    return Object.values(cart).reduce((total, quantity) => total + quantity, 0);
}

function formatPrice(amount) {
    return `$${amount.toFixed(2)}`;
}

function updateCartCount() {
    document.querySelectorAll('.cart-count').forEach((count) => {
        count.textContent = itemCount();
    });
}

let toastTimer;

function showToast(message) {
    const toast = document.querySelector('.toast');

    if (!toast) {
        return;
    }

    toast.textContent = message;
    toast.classList.add('show');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove('show'), 2200);
}

function renderCart() {
    const itemsElement = document.querySelector('.cart-items');

    if (!itemsElement) {
        return;
    }

    itemsElement.replaceChildren();
    let subtotal = 0;

    Object.entries(cart).forEach(([id, quantity]) => {
        const item = catalog[id];
        const lineTotal = item.price * quantity;
        subtotal += lineTotal;

        const row = document.createElement('article');
        row.className = 'cart-item';

        const image = document.createElement('img');
        image.src = item.image;
        image.alt = item.name;

        const details = document.createElement('div');
        const name = document.createElement('h3');
        name.textContent = item.name;
        const unitPrice = document.createElement('span');
        unitPrice.className = 'cart-item-price';
        unitPrice.textContent = `${formatPrice(item.price)} each`;

        const controls = document.createElement('div');
        controls.className = 'quantity-control';
        controls.innerHTML = `<button type="button" data-quantity="-1" data-id="${id}" aria-label="Remove one ${item.name}">−</button><span>${quantity}</span><button type="button" data-quantity="1" data-id="${id}" aria-label="Add one ${item.name}">+</button><button class="remove-item" type="button" data-remove="${id}">Remove</button>`;
        details.append(name, unitPrice, controls);

        const total = document.createElement('b');
        total.className = 'cart-item-total';
        total.textContent = formatPrice(lineTotal);
        row.append(image, details, total);
        itemsElement.append(row);
    });

    const delivery = subtotal === 0 || subtotal >= 35 ? 0 : 3.5;
    const empty = document.querySelector('.empty-cart');
    const countLabel = document.querySelector('.cart-item-count');
    const deliveryLabel = document.querySelector('[data-delivery]');
    const checkout = document.querySelector('[data-checkout]');

    empty.classList.toggle('visible', itemCount() === 0);
    countLabel.textContent = `(${itemCount()} ${itemCount() === 1 ? 'item' : 'items'})`;
    document.querySelector('[data-subtotal]').textContent = formatPrice(subtotal);
    deliveryLabel.textContent = subtotal === 0 ? '—' : delivery === 0 ? 'Free' : formatPrice(delivery);
    document.querySelector('[data-total]').textContent = formatPrice(subtotal + delivery);
    checkout.disabled = itemCount() === 0;
}

function renderPaymentPage() {
    const form = document.querySelector('[data-payment-form]');

    if (!form) {
        return;
    }

    const itemsElement = document.querySelector('[data-payment-items]');
    const inputsElement = document.querySelector('[data-items-input]');
    const submitButton = document.querySelector('[data-payment-submit]');
    const emptyState = document.querySelector('.payment-empty');
    let subtotal = 0;

    itemsElement.replaceChildren();
    inputsElement.replaceChildren();

    Object.entries(cart).forEach(([id, quantity]) => {
        const item = catalog[id];
        const lineTotal = item.price * quantity;
        subtotal += lineTotal;

        const row = document.createElement('div');
        row.className = 'payment-summary-item';

        const label = document.createElement('span');
        label.textContent = `${quantity} × ${item.name}`;
        const price = document.createElement('b');
        price.textContent = formatPrice(lineTotal);
        row.append(label, price);
        itemsElement.append(row);

        const input = document.createElement('input');
        input.type = 'hidden';
        input.name = `items[${id}]`;
        input.value = quantity;
        inputsElement.append(input);
    });

    const isEmpty = itemCount() === 0;
    const delivery = subtotal === 0 || subtotal >= 35 ? 0 : 3.5;

    form.hidden = isEmpty;
    emptyState.classList.toggle('visible', isEmpty);
    submitButton.disabled = isEmpty;
    document.querySelector('[data-payment-subtotal]').textContent = formatPrice(subtotal);
    document.querySelector('[data-payment-delivery]').textContent = isEmpty ? '—' : delivery === 0 ? 'Free' : formatPrice(delivery);
    document.querySelector('[data-payment-total]').textContent = formatPrice(subtotal + delivery);

    const selectedMethod = form.querySelector('input[name="payment_method"]:checked').value;
    form.querySelectorAll('.payment-option').forEach((option) => {
        option.classList.toggle('selected', option.querySelector('input').checked);
    });
    document.querySelector('[data-online-note]').hidden = selectedMethod !== 'online';
}

document.addEventListener('click', (event) => {
    const addButton = event.target.closest('[data-add]');

    if (addButton) {
        const id = addButton.dataset.id;
        cart[id] = (cart[id] || 0) + 1;
        saveCart();
        updateCartCount();
        renderCart();
        showToast(`${catalog[id].name} added to your order`);
    }

    const filterButton = event.target.closest('[data-filter]');

    if (filterButton) {
        document.querySelectorAll('[data-filter]').forEach((button) => {
            button.classList.toggle('active', button === filterButton);
        });

        document.querySelectorAll('[data-category]').forEach((card) => {
            card.hidden = filterButton.dataset.filter !== 'all'
                && card.dataset.category !== filterButton.dataset.filter;
        });
    }

    const quantityButton = event.target.closest('[data-quantity]');

    if (quantityButton) {
        const id = quantityButton.dataset.id;
        cart[id] += Number(quantityButton.dataset.quantity);

        if (cart[id] <= 0) {
            delete cart[id];
        }

        saveCart();
        updateCartCount();
        renderCart();
    }

    const removeButton = event.target.closest('[data-remove]');

    if (removeButton) {
        delete cart[removeButton.dataset.remove];
        saveCart();
        updateCartCount();
        renderCart();
    }

    if (event.target.closest('[data-checkout]')) {
        const checkout = event.target.closest('[data-checkout]');

        if (itemCount() > 0) {
            window.location.assign(checkout.dataset.checkoutUrl);
        }
    }

    const toggle = event.target.closest('.menu-toggle');

    if (toggle) {
        const nav = document.querySelector('.main-nav');
        const isOpen = nav.classList.toggle('open');
        toggle.setAttribute('aria-expanded', String(isOpen));
    }
});

document.addEventListener('change', (event) => {
    if (event.target.matches('input[name="payment_method"]')) {
        renderPaymentPage();
    }
});

if (document.querySelector('[data-order-complete]')) {
    cart = {};
    saveCart();
}

updateCartCount();
renderCart();
renderPaymentPage();
