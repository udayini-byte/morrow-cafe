@extends('layouts.cafe')

@section('title', 'Payment')

@section('content')
    <section class="page-intro cart-intro">
        <span class="eyebrow"><span class="eyebrow-line"></span> ONE LAST LITTLE THING</span>
        <h1>Make it <em>official.</em></h1>
        <p>Your good things are almost on their way. Choose how you'd like to pay.</p>
    </section>
    <section class="payment-layout section" data-payment-page>
        <div class="payment-main">
            <div class="payment-empty">
                <span class="empty-icon">☕</span>
                <h2>Your order is waiting to be filled.</h2>
                <p>Add a little something from the menu before checking out.</p>
                <a class="button button-dark" href="{{ route('menu') }}">Explore the menu <span>↗</span></a>
            </div>
            <form id="payment-form" class="payment-form" data-payment-form method="POST" action="{{ route('checkout.store') }}">
                @csrf
                @if ($errors->any())
                    <div class="form-errors" role="alert">
                        <b>We couldn't place that order.</b>
                        <p>Please check your details and try again.</p>
                    </div>
                @endif
                <section class="checkout-card">
                    <div class="checkout-step"><span>01</span><div><h2>Your details</h2><p>Where should we send your order updates?</p></div></div>
                    <div class="customer-fields">
                        <label class="form-field">Name <span>*</span>
                            <input type="text" name="customer_name" value="{{ old('customer_name') }}" autocomplete="name" maxlength="255" required>
                            @error('customer_name')<small>{{ $message }}</small>@enderror
                        </label>
                        <label class="form-field">Email address <span>*</span>
                            <input type="email" name="customer_email" value="{{ old('customer_email') }}" autocomplete="email" maxlength="255" required>
                            @error('customer_email')<small>{{ $message }}</small>@enderror
                        </label>
                        <label class="form-field field-wide">Phone <span class="field-optional">optional</span>
                            <input type="tel" name="customer_phone" value="{{ old('customer_phone') }}" autocomplete="tel" maxlength="30">
                            @error('customer_phone')<small>{{ $message }}</small>@enderror
                        </label>
                    </div>
                </section>

                <section class="checkout-card">
                    <div class="checkout-step"><span>02</span><div><h2>How would you like to pay?</h2><p>Pick whichever feels right.</p></div></div>
                    <div class="payment-options">
                        <label class="payment-option selected">
                            <input type="radio" name="payment_method" value="cash" checked>
                            <span class="payment-option-icon">▣</span>
                            <span class="payment-option-copy"><b>Cash</b><small>Pay when your order arrives</small></span>
                            <span class="payment-option-check" aria-hidden="true">✓</span>
                        </label>
                        <label class="payment-option">
                            <input type="radio" name="payment_method" value="online">
                            <span class="payment-option-icon">↗</span>
                            <span class="payment-option-copy"><b>Online payment</b><small>Demo only — no charge is made</small></span>
                            <span class="payment-option-check" aria-hidden="true">✓</span>
                        </label>
                    </div>
                    <p class="demo-payment-note" data-online-note hidden>Online payments are in demo mode here: this places a pending order and does not charge a card.</p>
                    @error('payment_method')<p class="field-error">{{ $message }}</p>@enderror
                </section>
                <div data-items-input></div>
                @error('items')<p class="field-error">{{ $message }}</p>@enderror
            </form>
        </div>

        <aside class="order-summary payment-summary">
            <h2>Your order</h2>
            <div class="payment-summary-items" data-payment-items aria-live="polite"></div>
            <div class="summary-row"><span>Subtotal</span><b data-payment-subtotal>$0.00</b></div>
            <div class="summary-row"><span>Delivery</span><b data-payment-delivery>—</b></div>
            <div class="summary-divider"></div>
            <div class="summary-row summary-total"><span>Total</span><b data-payment-total>$0.00</b></div>
            <button class="button button-dark checkout-button" type="submit" form="payment-form" data-payment-submit disabled>Place demo order <span>↗</span></button>
            <div class="secure-note">♡ &nbsp; No card details are collected in this demo</div>
        </aside>
    </section>
@endsection
