<x-app-layout>
    @php
        $appId       = $game['app_id']         ?? $game['appid']        ?? null;
        $title       = $game['title']          ?? $game['name']         ?? 'Unknown Game';
        $tags        = $game['tags']            ?? [];
        $description = $game['description']    ?? 'No description available.';
        $posRatio    = isset($game['positive_ratio']) ? (float) $game['positive_ratio'] : null;
        $price       = isset($game['price_final'])    ? (float) $game['price_final']    : null;
        $releaseDate = $game['date_release']    ?? null;

        if (is_string($tags)) {
            $decoded = json_decode($tags, true);
            $tags = is_array($decoded) ? $decoded : array_filter(array_map('trim', explode(',', $tags)));
        }
        $tags = array_values((array) $tags);

        if ($posRatio === null) {
            $badgeBg = '#2a475e'; $badgeText = '#8f98a0'; $badgeLabel = 'N/A';
        } elseif ($posRatio >= 80) {
            $badgeBg = '#1a4a1a'; $badgeText = '#57cbde'; $badgeLabel = number_format($posRatio, 0) . '% Positive';
        } elseif ($posRatio >= 60) {
            $badgeBg = '#4a3a00'; $badgeText = '#f0c040'; $badgeLabel = number_format($posRatio, 0) . '% Mixed';
        } else {
            $badgeBg = '#4a0000'; $badgeText = '#f04040'; $badgeLabel = number_format($posRatio, 0) . '% Negative';
        }

        $priceLabel = $price === null ? '' : ($price == 0 ? 'Free' : '$' . number_format($price, 2));
        $isFree     = $price !== null && $price == 0;
    @endphp

    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">

        {{-- Breadcrumb --}}
        <nav class="mb-6 text-sm" aria-label="Breadcrumb">
            <ol class="flex items-center space-x-2" style="color: var(--text-dim);">
                <li><a href="{{ route('home') }}" style="color: #1a9fff;" onmouseover="this.style.color='#66c0f4'" onmouseout="this.style.color='#1a9fff'">Home</a></li>
                <li aria-hidden="true">/</li>
                <li class="truncate max-w-xs" aria-current="page">{{ $title }}</li>
            </ol>
        </nav>

        {{-- Game header --}}
        <div class="rounded-lg overflow-hidden mb-8" style="background-color: var(--bg-card); border: 1px solid var(--border-color);">
            {{-- Banner --}}
            <div class="h-48 w-full flex items-center justify-center"
                 style="background: linear-gradient(135deg, #1e2d3d 0%, #2a475e 100%);">
                <svg class="h-20 w-20 opacity-20" fill="currentColor" viewBox="0 0 24 24"
                     aria-hidden="true" style="color: #1a9fff;">
                    <path d="M21 6H3a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h18a1 1 0 0 0 1-1V7a1 1 0 0 0-1-1zm-1 10H4V8h16v8zM8 10h2v2H8zm0 3h2v2H8zm3-3h2v2h-2zm3 0h2v2h-2zm-3 3h2v2h-2zm3 0h2v2h-2z"/>
                </svg>
            </div>

            <div class="p-6">
                <div class="flex flex-wrap items-start justify-between gap-4">
                    <div class="flex-1 min-w-0">
                        <h1 class="text-3xl font-bold mb-3" style="color: var(--text-primary);">{{ $title }}</h1>

                        {{-- Badges row --}}
                        <div class="flex flex-wrap items-center gap-3 mb-4">
                            @if ($posRatio !== null)
                                <span class="px-3 py-1 rounded text-sm font-medium"
                                      style="background-color: {{ $badgeBg }}; color: {{ $badgeText }};">
                                    {{ $badgeLabel }}
                                </span>
                            @endif
                            @if ($priceLabel)
                                <span class="px-3 py-1 rounded text-sm font-semibold"
                                      style="background-color: var(--bg-primary); color: var(--text-primary); border: 1px solid var(--border-color);">
                                    {{ $priceLabel }}
                                </span>
                            @endif
                            @if ($releaseDate)
                                <span class="text-sm" style="color: var(--text-dim);">
                                    Released: {{ is_string($releaseDate) ? $releaseDate : date('M j, Y', strtotime($releaseDate)) }}
                                </span>
                            @endif
                        </div>

                        {{-- Tags --}}
                        @if (!empty($tags))
                            <div class="flex flex-wrap gap-2 mb-4" aria-label="Tags">
                                @foreach ($tags as $tag)
                                    <span class="px-2.5 py-1 rounded-full text-xs"
                                          style="background-color: var(--border-color); color: var(--text-dim);">
                                        {{ is_array($tag) ? ($tag['description'] ?? '') : $tag }}
                                    </span>
                                @endforeach
                            </div>
                        @endif
                    </div>
                </div>

                {{-- Description --}}
                <div class="mt-2">
                    <h2 class="text-sm font-semibold uppercase tracking-wider mb-2" style="color: var(--text-dim);">About</h2>
                    <p class="text-sm leading-relaxed" style="color: var(--text-primary);">{{ $description }}</p>
                </div>

                {{-- Play / Buy button --}}
                @if ($appId)
                    <div class="mt-6 flex items-center gap-4">
                        @auth
                            <button
                                type="button"
                                data-app-id="{{ $appId }}"
                                data-action="{{ $isFree ? 'play' : 'buy' }}"
                                onclick="recordInteraction(this)"
                                class="px-6 py-3 rounded text-sm font-semibold transition-opacity duration-150 hover:opacity-80 focus:outline-none focus:ring-2 focus:ring-offset-2"
                                style="{{ $isFree
                                    ? 'background-color: #4c6b22; color: #c6d4df;'
                                    : 'background-color: #1a5276; color: #c6d4df;' }}"
                                aria-label="{{ $isFree ? 'Play' : 'Buy' }} {{ $title }}">
                                {{ $isFree ? '▶ Play Now' : '🛒 Buy Now' }}
                            </button>
                            <span id="detail-interaction-msg" class="text-sm" style="color: #57cbde;" aria-live="polite"></span>
                        @else
                            <a href="{{ route('login') }}"
                               class="px-6 py-3 rounded text-sm font-semibold transition-opacity duration-150 hover:opacity-80"
                               style="{{ $isFree
                                   ? 'background-color: #4c6b22; color: #c6d4df;'
                                   : 'background-color: #1a5276; color: #c6d4df;' }}"
                               aria-label="Log in to {{ $isFree ? 'play' : 'buy' }} {{ $title }}">
                                {{ $isFree ? '▶ Play Now' : '🛒 Buy Now' }}
                            </a>
                        @endauth
                    </div>
                @endif
            </div>
        </div>

        {{-- Similar games --}}
        <section aria-labelledby="similar-heading">
            <h2 id="similar-heading" class="text-xl font-bold mb-4" style="color: var(--text-primary);">Similar Games</h2>
            <x-game-grid :games="$similarGames"
                         :skeleton-count="10"
                         empty-message="No similar games found."
                         empty-subtext="We couldn't find games similar to this one right now." />
        </section>

    </div>
</x-app-layout>
