<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="theme-color" content="#f8f6f1">
    <title>@yield('title', 'Morrow Café') — Morrow Café</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@500;600;700&display=swap" rel="stylesheet">
    @vite(['resources/css/app.css', 'resources/js/app.js'])
</head>
<body>
    <div class="announcement">A little comfort, made fresh daily.</div>
    <header class="site-header">
        <a class="brand" href="{{ route('home') }}" aria-label="Morrow Café home">
            <span class="brand-mark">m.</span>
            <span class="brand-name">morrow<span>café & kitchen</span></span>
        </a>
        <button class="menu-toggle" type="button" aria-label="Toggle navigation" aria-expanded="false">☰</button>
        <nav class="main-nav" aria-label="Main navigation">
            <a class="{{ request()->routeIs('home') ? 'active' : '' }}" href="{{ route('home') }}">Home</a>
            <a class="{{ request()->routeIs('menu') ? 'active' : '' }}" href="{{ route('menu') }}">Our menu</a>
            <a href="{{ route('home') }}#story">Our story</a>
        </nav>
        <a class="header-order" href="{{ route('cart') }}">Your order <span class="cart-count" aria-live="polite">0</span></a>
    </header>

    <main>
        @yield('content')
    </main>

    <footer class="site-footer">
        <a class="brand footer-brand" href="{{ route('home') }}">
            <span class="brand-mark">m.</span>
            <span class="brand-name">morrow<span>café & kitchen</span></span>
        </a>
        <p>Good food. Unhurried moments. Made for you.</p>
        <span class="footer-hours">Every day · 8am–8pm</span>
    </footer>
    <div class="toast" role="status" aria-live="polite"></div>
</body>
</html>
