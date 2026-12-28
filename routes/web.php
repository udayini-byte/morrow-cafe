<?php

use App\Http\Controllers\CheckoutController;
use Illuminate\Support\Facades\Route;

Route::view('/', 'pages.home')->name('home');
Route::view('/menu', 'pages.menu')->name('menu');
Route::view('/cart', 'pages.cart')->name('cart');
Route::get('/payment', [CheckoutController::class, 'showPayment'])->name('payment');
Route::post('/checkout', [CheckoutController::class, 'store'])->name('checkout.store');
Route::get('/order-complete/{orderNumber}', [CheckoutController::class, 'complete'])->name('checkout.complete');
