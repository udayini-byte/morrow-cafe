<?php

namespace Tests\Feature;

use App\Enums\PaymentMethod;
use App\Models\Order;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class CheckoutTest extends TestCase
{
    use RefreshDatabase;

    public function test_payment_page_offers_cash_and_online_options(): void
    {
        $this->get(route('payment'))
            ->assertOk()
            ->assertSee('value="cash"', false)
            ->assertSee('value="online"', false);
    }

    public function test_cash_checkout_saves_server_priced_order_items_and_receipt(): void
    {
        $response = $this->post(route('checkout.store'), [
            'customer_name' => 'Avery Guest',
            'customer_email' => 'avery@example.test',
            'payment_method' => 'cash',
            'items' => [
                'honey-latte' => 2,
                'croissant' => 1,
            ],
        ]);

        $order = Order::with(['items', 'paymentReceipts'])->firstOrFail();

        $response->assertRedirect(route('checkout.complete', $order->order_number));
        $this->assertSame('17.00', $order->subtotal);
        $this->assertSame('3.50', $order->delivery_fee);
        $this->assertSame('20.50', $order->total);
        $this->assertCount(2, $order->items);
        $this->assertSame(PaymentMethod::Cash, $order->paymentReceipts->first()->payment_method);
        $this->assertSame('pending', $order->paymentReceipts->first()->status);
    }

    public function test_online_checkout_stays_pending_without_charging(): void
    {
        $this->post(route('checkout.store'), [
            'customer_name' => 'Avery Guest',
            'customer_email' => 'avery@example.test',
            'payment_method' => 'online',
            'items' => ['avocado-toast' => 1],
        ])->assertRedirect();

        $receipt = Order::firstOrFail()->paymentReceipts()->firstOrFail();

        $this->assertSame(PaymentMethod::Online, $receipt->payment_method);
        $this->assertSame('pending', $receipt->status);
        $this->assertNull($receipt->transaction_reference);
        $this->get(route('checkout.complete', $receipt->order->order_number))
            ->assertOk()
            ->assertSee('No online payment was collected.');
    }

    public function test_checkout_rejects_unknown_menu_items(): void
    {
        $this->from(route('payment'))->post(route('checkout.store'), [
            'customer_name' => 'Avery Guest',
            'customer_email' => 'avery@example.test',
            'payment_method' => 'cash',
            'items' => ['unlisted-item' => 1],
        ])->assertSessionHasErrors('items');

        $this->assertDatabaseCount('orders', 0);
    }
}
