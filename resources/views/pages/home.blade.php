@extends('layouts.cafe')

@section('title', 'A brighter kind of comfort')

@section('content')
    <section class="hero">
        <div class="hero-copy">
            <span class="eyebrow"><span class="eyebrow-line"></span> YOUR NEIGHBORHOOD HAPPY PLACE</span>
            <h1>A little more<br>joy in <em>every bite.</em></h1>
            <p>Thoughtful ingredients, familiar favorites, and something delicious for whatever today brings.</p>
            <div class="hero-actions">
                <a class="button button-dark" href="{{ route('menu') }}">Explore the menu <span>↗</span></a>
                <span class="hero-note"><span class="note-icon">✳</span> Made fresh, always</span>
            </div>
            <div class="hero-rating"><span>★★★★★</span> <b>4.9</b> <span class="rating-muted">from 1,200+ happy guests</span></div>
        </div>
        <div class="hero-visual">
            <img src="https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=1200&q=85" alt="Freshly brewed coffee and a pastry on a cafe table">
            <div class="floating-note"><span>☕</span><div><b>Your new favorite</b><small>is just around the corner</small></div></div>
            <div class="image-stamp">GOOD<br>THINGS<br>GROW HERE</div>
        </div>
    </section>

    <section class="promise-strip">
        <span>✦ Locally sourced</span><i></i><span>✦ Made with love</span><i></i><span>✦ Always a warm welcome</span><i></i><span>✦ Your table is ready</span>
    </section>

    <section class="section featured-section">
        <div class="section-heading">
            <div><span class="eyebrow">A FEW CROWD FAVORITES</span><h2>Good things, <em>coming up.</em></h2></div>
            <a class="text-link" href="{{ route('menu') }}">See the whole menu <span>→</span></a>
        </div>
        <div class="product-grid">
            <article class="product-card">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80" alt="Avocado toast with egg"><span class="product-tag">ALL DAY FAVORITE</span></div>
                <div class="product-info"><div><h3>Garden avocado toast</h3><p>Sourdough, smashed avocado, chili crunch</p></div><div class="product-bottom"><b>$12</b><button class="add-button" type="button" data-add data-id="avocado-toast" data-name="Garden avocado toast" data-price="12" data-image="https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=800&q=80" aria-label="Add Garden avocado toast to your order">+</button></div></div>
            </article>
            <article class="product-card">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=800&q=80" alt="Latte in a ceramic cup"><span class="product-tag">BARISTA PICK</span></div>
                <div class="product-info"><div><h3>Honey oat latte</h3><p>Double espresso, oat milk, local honey</p></div><div class="product-bottom"><b>$6</b><button class="add-button" type="button" data-add data-id="honey-latte" data-name="Honey oat latte" data-price="6" data-image="https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=800&q=80" aria-label="Add Honey oat latte to your order">+</button></div></div>
            </article>
            <article class="product-card">
                <div class="product-image"><img src="https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=800&q=80" alt="Fresh flaky croissants"><span class="product-tag">BAKED THIS MORNING</span></div>
                <div class="product-info"><div><h3>Butter cloud croissant</h3><p>Flaky, golden, baked fresh every morning</p></div><div class="product-bottom"><b>$5</b><button class="add-button" type="button" data-add data-id="croissant" data-name="Butter cloud croissant" data-price="5" data-image="https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=800&q=80" aria-label="Add Butter cloud croissant to your order">+</button></div></div>
            </article>
        </div>
    </section>

    <section class="story-section" id="story">
        <div class="story-image"><img src="https://images.unsplash.com/photo-1445116572660-236099ec97a0?auto=format&fit=crop&w=1100&q=85" alt="The warm, inviting interior of Morrow Café"></div>
        <div class="story-copy"><span class="eyebrow">A GOOD PLACE TO LAND</span><h2>Come as you are.<br><em>Stay a little.</em></h2><p>We believe the best days have a good cup of coffee, something lovely to eat, and a place where you can just be. Pull up a chair — we saved you one.</p><a class="text-link" href="{{ route('menu') }}">Find your new favorite <span>→</span></a></div>
    </section>

    <section class="bottom-cta"><span>Something delicious is waiting.</span><a class="button button-light" href="{{ route('menu') }}">Order something good <span>↗</span></a></section>
@endsection
