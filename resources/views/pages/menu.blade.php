@extends('layouts.cafe')

@section('title', 'Our menu')

@section('content')
    <section class="page-intro menu-intro">
        <span class="eyebrow"><span class="eyebrow-line"></span> GOOD FOOD, GOOD MOOD</span>
        <h1>Made fresh.<br><em>Made for you.</em></h1>
        <p>Everyday favorites, a little something special, and plenty of reasons to stay for one more bite.</p>
        <div class="menu-meta"><span>✦ All day, every day</span><span>✦ Made to order</span><span>✦ Local ingredients</span></div>
    </section>
    <section class="section menu-section">
        <div class="menu-toolbar">
            <div class="category-tabs" role="group" aria-label="Filter menu by category">
                <button class="category-tab active" type="button" data-filter="all">Everything <span>06</span></button>
                <button class="category-tab" type="button" data-filter="food">From the kitchen <span>03</span></button>
                <button class="category-tab" type="button" data-filter="drinks">Coffee & drinks <span>02</span></button>
                <button class="category-tab" type="button" data-filter="bakery">Bakery <span>01</span></button>
            </div>
            <span class="menu-note">A little love goes into every order <span>♡</span></span>
        </div>
        <div class="product-grid menu-grid">
            <article class="product-card" data-category="food">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80" alt="Avocado toast with egg"><span class="product-tag">ALL DAY FAVORITE</span></div>
                <div class="product-info"><div><h3>Garden avocado toast</h3><p>Sourdough, smashed avocado, chili crunch</p></div><div class="product-bottom"><b>$12</b><button class="add-button" type="button" data-add data-id="avocado-toast" data-name="Garden avocado toast" data-price="12" data-image="https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80" aria-label="Add Garden avocado toast to your order">+</button></div></div>
            </article>
            <article class="product-card" data-category="food">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80" alt="A wholesome breakfast bowl"><span class="product-tag">A LITTLE SUNSHINE</span></div>
                <div class="product-info"><div><h3>Sunday morning bowl</h3><p>Soft eggs, greens, crispy potatoes, sourdough</p></div><div class="product-bottom"><b>$15</b><button class="add-button" type="button" data-add data-id="morning-bowl" data-name="Sunday morning bowl" data-price="15" data-image="https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80" aria-label="Add Sunday morning bowl to your order">+</button></div></div>
            </article>
            <article class="product-card" data-category="food">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80" alt="Grilled sandwich served with greens"><span class="product-tag">LUNCH BOX HERO</span></div>
                <div class="product-info"><div><h3>Golden hour sandwich</h3><p>Grilled sourdough, cheddar, tomato jam</p></div><div class="product-bottom"><b>$14</b><button class="add-button" type="button" data-add data-id="golden-sandwich" data-name="Golden hour sandwich" data-price="14" data-image="https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80" aria-label="Add Golden hour sandwich to your order">+</button></div></div>
            </article>
            <article class="product-card" data-category="drinks">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=800&q=80" alt="Latte in a ceramic cup"><span class="product-tag">BARISTA PICK</span></div>
                <div class="product-info"><div><h3>Honey oat latte</h3><p>Double espresso, oat milk, local honey</p></div><div class="product-bottom"><b>$6</b><button class="add-button" type="button" data-add data-id="honey-latte" data-name="Honey oat latte" data-price="6" data-image="https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=800&q=80" aria-label="Add Honey oat latte to your order">+</button></div></div>
            </article>
            <article class="product-card" data-category="drinks">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1517701604599-bb29b565090c?auto=format&fit=crop&w=800&q=80" alt="Iced matcha drink"><span class="product-tag">COOL & KIND</span></div>
                <div class="product-info"><div><h3>Garden matcha</h3><p>Stone-ground matcha, vanilla, your choice of milk</p></div><div class="product-bottom"><b>$7</b><button class="add-button" type="button" data-add data-id="garden-matcha" data-name="Garden matcha" data-price="7" data-image="https://images.unsplash.com/photo-1517701604599-bb29b565090c?auto=format&fit=crop&w=800&q=80" aria-label="Add Garden matcha to your order">+</button></div></div>
            </article>
            <article class="product-card" data-category="bakery">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=800&q=80" alt="Fresh flaky croissants"><span class="product-tag">BAKED THIS MORNING</span></div>
                <div class="product-info"><div><h3>Butter cloud croissant</h3><p>Flaky, golden, baked fresh every morning</p></div><div class="product-bottom"><b>$5</b><button class="add-button" type="button" data-add data-id="croissant" data-name="Butter cloud croissant" data-price="5" data-image="https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=800&q=80" aria-label="Add Butter cloud croissant to your order">+</button></div></div>
            </article>
        </div>
    </section>
    <section class="bottom-cta"><span>Found your new favorite?</span><a class="button button-light" href="{{ route('cart') }}">Head to your order <span>↗</span></a></section>
@endsection
