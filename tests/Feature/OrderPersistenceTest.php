<?php

namespace Tests\Feature;

use App\Enums\PaymentMethod;
use App\Models\Order;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class OrderPersistenceTest extends TestCase
{
    use RefreshDatabase;

    public function test_order_items_and_cash_or_online_receipts_are_persisted(): void
    {
        $order = Order::create([
            'order_number' => 'ORD-1001',
            'customer_name' => 'Avery Guest',
            'customer_email' => 'avery@example.test',
            'status' => 'pending',
            'subtotal' => 17.00,
            'delivery_fee' => 3.50,
            'total' => 20.50,
        ]);

        $order->items()->create([
            'product_key' => 'honey-latte',
            'item_name' => 'Honey oat latte',
            'quantity' => 2,
            'unit_price' => 6.00,
            'line_total' => 12.00,
        ]);

        $cashReceipt = $order->paymentReceipts()->create([
            'receipt_number' => 'RCT-1001',
            'payment_method' => PaymentMethod::Cash,
            'status' => 'pending',
            'amount' => 20.50,
        ]);

        $onlineReceipt = $order->paymentReceipts()->create([
            'receipt_number' => 'RCT-1002',
            'payment_method' => PaymentMethod::Online,
            'status' => 'paid',
            'amount' => 20.50,
            'transaction_reference' => 'PAY-12345',
            'paid_at' => now(),
        ]);

        $this->assertSame(1, $order->items()->count());
        $this->assertSame(2, $order->paymentReceipts()->count());
        $this->assertSame(PaymentMethod::Cash, $cashReceipt->payment_method);
        $this->assertSame(PaymentMethod::Online, $onlineReceipt->payment_method);
        $this->assertSame('ORD-1001', $cashReceipt->order->order_number);
    }
}
