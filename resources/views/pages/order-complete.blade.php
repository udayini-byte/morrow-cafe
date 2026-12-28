@extends('layouts.cafe')

@section('title', 'Order received')

@section('content')
    <section class="order-confirmation section" data-order-complete>
        <span class="confirmation-mark">✓</span>
        <span class="eyebrow">THANKS FOR ORDERING WITH MORROW</span>
        <h1>Your order is <em>in.</em></h1>
        <p class="confirmation-intro">We've got the good stuff from here. Your order number is <b>{{ $order->order_number }}</b>.</p>
        <div class="confirmation-card">
            <div class="confirmation-heading"><div><span class="eyebrow">ORDER SUMMARY</span><h2>A little lineup</h2></div><span class="status-pill">{{ ucfirst($order->status) }}</span></div>
            @foreach ($order->items as $item)
                <div class="confirmation-item"><span>{{ $item->quantity }} × {{ $item->item_name }}</span><b>${{ number_format((float) $item->line_total, 2) }}</b></div>
            @endforeach
            <div class="confirmation-divider"></div>
            <div class="confirmation-item"><span>Subtotal</span><b>${{ number_format((float) $order->subtotal, 2) }}</b></div>
            <div class="confirmation-item"><span>Delivery</span><b>{{ (float) $order->delivery_fee === 0.0 ? 'Free' : '$' . number_format((float) $order->delivery_fee, 2) }}</b></div>
            <div class="confirmation-item confirmation-total"><span>Total</span><b>${{ number_format((float) $order->total, 2) }}</b></div>
            <div class="payment-receipt">
                <span class="receipt-icon">{{ $receipt->payment_method === \App\Enums\PaymentMethod::Cash ? '▣' : '↗' }}</span>
                <div><b>{{ $receipt->payment_method === \App\Enums\PaymentMethod::Cash ? 'Cash on delivery' : 'Online payment' }}</b><small>Receipt {{ $receipt->receipt_number }} · {{ ucfirst($receipt->status) }}</small></div>
            </div>
        </div>
        <p class="confirmation-demo">This is a demo checkout. No online payment was collected.</p>
        <a class="button button-dark" href="{{ route('menu') }}">Back to the menu <span>↗</span></a>
    </section>
@endsection
