<?php

namespace App\Http\Controllers;

use App\Enums\PaymentMethod;
use App\Models\Order;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\Rule;
use Illuminate\Validation\ValidationException;
use Illuminate\Support\Str;

class CheckoutController extends Controller
{
    private const MENU = [
        'avocado-toast' => ['name' => 'Garden avocado toast', 'price_cents' => 1200],
        'morning-bowl' => ['name' => 'Sunday morning bowl', 'price_cents' => 1500],
        'golden-sandwich' => ['name' => 'Golden hour sandwich', 'price_cents' => 1400],
        'honey-latte' => ['name' => 'Honey oat latte', 'price_cents' => 600],
        'garden-matcha' => ['name' => 'Garden matcha', 'price_cents' => 700],
        'croissant' => ['name' => 'Butter cloud croissant', 'price_cents' => 500],
    ];

    public function showPayment()
    {
        return view('pages.payment');
    }

    public function store(Request $request)
    {
        $validated = $request->validate([
            'customer_name' => ['required', 'string', 'max:255'],
            'customer_email' => ['required', 'email', 'max:255'],
            'customer_phone' => ['nullable', 'string', 'max:30'],
            'payment_method' => ['required', Rule::enum(PaymentMethod::class)],
            'items' => ['required', 'array', 'min:1', 'max:20'],
            'items.*' => ['required', 'integer', 'min:1', 'max:99'],
        ]);

        if (array_diff(array_keys($validated['items']), array_keys(self::MENU))) {
            throw ValidationException::withMessages([
                'items' => 'Your order contains a menu item that is no longer available.',
            ]);
        }

        $subtotalCents = 0;
        $orderItems = [];

        foreach ($validated['items'] as $productKey => $quantity) {
            $item = self::MENU[$productKey];
            $quantity = (int) $quantity;
            $lineTotalCents = $item['price_cents'] * $quantity;
            $subtotalCents += $lineTotalCents;
            $orderItems[] = [
                'product_key' => $productKey,
                'item_name' => $item['name'],
                'quantity' => $quantity,
                'unit_price' => number_format($item['price_cents'] / 100, 2, '.', ''),
                'line_total' => number_format($lineTotalCents / 100, 2, '.', ''),
            ];
        }

        $deliveryCents = $subtotalCents >= 3500 ? 0 : 350;
        $totalCents = $subtotalCents + $deliveryCents;
        $paymentMethod = PaymentMethod::from($validated['payment_method']);

        $order = DB::transaction(function () use (
            $request,
            $validated,
            $orderItems,
            $subtotalCents,
            $deliveryCents,
            $totalCents,
            $paymentMethod,
        ) {
            $order = Order::create([
                'order_number' => 'MOR-' . strtoupper((string) Str::ulid()),
                'user_id' => $request->user()?->id,
                'customer_name' => $validated['customer_name'],
                'customer_email' => $validated['customer_email'],
                'customer_phone' => $validated['customer_phone'] ?? null,
                'status' => 'pending',
                'subtotal' => number_format($subtotalCents / 100, 2, '.', ''),
                'delivery_fee' => number_format($deliveryCents / 100, 2, '.', ''),
                'total' => number_format($totalCents / 100, 2, '.', ''),
                'placed_at' => now(),
            ]);

            $order->items()->createMany($orderItems);
            $order->paymentReceipts()->create([
                'receipt_number' => 'RCT-' . strtoupper((string) Str::ulid()),
                'payment_method' => $paymentMethod,
                'status' => 'pending',
                'amount' => number_format($totalCents / 100, 2, '.', ''),
                'currency' => 'USD',
                'receipt_data' => [
                    'mode' => 'demo',
                    'payment_method' => $paymentMethod->value,
                ],
            ]);

            return $order;
        });

        return redirect()->route('checkout.complete', $order->order_number);
    }

    public function complete(string $orderNumber)
    {
        $order = Order::with(['items', 'paymentReceipts'])
            ->where('order_number', $orderNumber)
            ->firstOrFail();

        $receipt = $order->paymentReceipts->firstOrFail();

        return view('pages.order-complete', compact('order', 'receipt'));
    }
}
