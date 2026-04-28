<?php

use App\Http\Controllers\BrowseController;
use App\Http\Controllers\GameController;
use App\Http\Controllers\HistoryController;
use App\Http\Controllers\HomeController;
use App\Http\Controllers\InteractionController;
use App\Http\Controllers\LibraryController;
use App\Http\Controllers\ProfileController;
use App\Http\Controllers\RecommendationController;
use Illuminate\Support\Facades\Route;

// Homepage — popular games (accessible to guests and authenticated users)
Route::get('/', [HomeController::class, 'index'])->name('home');

// Browse page — accessible to guests and authenticated users
Route::get('/browse', [BrowseController::class, 'index'])->name('browse.index');

// Game pages
Route::get('/games/search', [GameController::class, 'search'])->name('games.search');
Route::get('/games/{app_id}', [GameController::class, 'show'])->name('games.show');

// Protected routes
Route::middleware('auth')->group(function () {
    Route::get('/recommendations', [RecommendationController::class, 'index'])->name('recommendations.index');
    Route::get('/history', [HistoryController::class, 'index'])->name('history.index');
    Route::get('/library', [LibraryController::class, 'index'])->name('library.index');
    Route::post('/interactions', [InteractionController::class, 'store'])->name('interactions.store');
    Route::get('/profile', [ProfileController::class, 'edit'])->name('profile.edit');
    Route::patch('/profile', [ProfileController::class, 'update'])->name('profile.update');
    Route::delete('/profile', [ProfileController::class, 'destroy'])->name('profile.destroy');
});

require __DIR__.'/auth.php';
