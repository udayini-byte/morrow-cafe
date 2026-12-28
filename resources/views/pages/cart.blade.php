@extends('layouts.cafe')

@section('title', 'Your order')

@section('content')
    <section class="page-intro cart-intro">
        <span class="eyebrow"><span class="eyebrow-line"></span> MADE WITH LOVE, ON ITS WAY</span>
        <h1>Your order, <em>your way.</em></h1>
        <p>Take a peek at your picks. There's always room for one more treat.</p>
    </section>
    <section class="cart-layout section">
        <div class="cart-main">
            <div class="cart-title-row"><h2>Your little lineup <span class="cart-item-count">(0 items)</span></h2><a class="text-link" href="{{ route('menu') }}">← Back to menu</a></div>
            <div class="cart-items" aria-live="polite"></div>
            <div class="empty-cart"><span class="empty-icon">☕</span><h3>It's a little quiet in here.</h3><p>Let's fix that with something delicious.</p><a class="button button-dark" href="{{ route('menu') }}">Explore the menu <span>↗</span></a></div>
            <div class="cart-note"><span>✳</span> Everything is made fresh when you order. We'll get right on it!</div>
        </div>
        <aside class="order-summary">
            <h2>The details</h2>
            <div class="summary-row"><span>Subtotal</span><b data-subtotal>$0.00</b></div>
            <div class="summary-row"><span>Delivery</span><b data-delivery>Calculated at checkout</b></div>
            <div class="summary-divider"></div>
            <div class="summary-row summary-total"><span>Total</span><b data-total>$0.00</b></div>
            <p class="delivery-hint">Free delivery on orders over $35</p>
            <button class="button button-dark checkout-button" type="button" data-checkout data-checkout-url="{{ route('payment') }}" disabled>Continue to payment <span>↗</span></button>
            <div class="secure-note">♡ &nbsp; Easy ordering, happy eating</div>
        </aside>
    </section>
@endsection
