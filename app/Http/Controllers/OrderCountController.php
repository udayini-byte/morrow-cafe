<?php

namespace App\Http\Controllers;

use App\Models\User;

class OrderCountController extends Controller
{
    public function show(User $user)
    {
        return $user->orders()->count();
    }
}
