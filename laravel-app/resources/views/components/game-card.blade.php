@props([
    'game'         => [],   // associative array with game data
    'loading'      => false, // show skeleton state
    'interactedIds' => [],
])

@if ($loading)
    {{-- Loading skeleton --}}
    <div class="rounded-lg overflow-hidden animate-pulse" style="background-color: var(--bg-card); border: 1px solid var(--border-color);" aria-hidden="true">
        <div class="h-36 w-full" style="background-color: var(--border-color);"></div>
        <div class="p-3 space-y-2">
            <div class="h-4 rounded w-3/4" style="background-color: var(--border-color);"></div>
            <div class="h-3 rounded w-1/2" style="background-color: var(--border-color);"></div>
            <div class="flex space-x-1 mt-2">
                <div class="h-5 w-14 rounded-full" style="background-color: var(--border-color);"></div>
                <div class="h-5 w-14 rounded-full" style="background-color: var(--border-color);"></div>
            </div>
        </div>
    </div>
@else
    @php
        $appId        = $game['app_id']       ?? $game['appid']        ?? null;
        $title        = $game['title']         ?? $game['name']         ?? 'Unknown Game';
        $posRatio     = isset($game['positive_ratio']) ? (float) $game['positive_ratio'] : null;
        $price        = isset($game['price_final'])    ? (float) $game['price_final']    : null;
        $tags         = $game['tags']          ?? [];
        $description  = $game['description']   ?? '';

        // Normalise tags: may arrive as JSON string, array, or comma-separated string
        if (is_string($tags)) {
            $decoded = json_decode($tags, true);
            $tags = is_array($decoded) ? $decoded : array_filter(array_map('trim', explode(',', $tags)));
        }
        $tags = array_values((array) $tags);

        // Positive ratio badge colour
        if ($posRatio === null) {
            $badgeBg    = 'var(--border-color)';
            $badgeText  = 'var(--text-dim)';
            $badgeLabel = 'N/A';
        } elseif ($posRatio >= 80) {
            $badgeBg    = '#1a4a1a';
            $badgeText  = '#57cbde';
            $badgeLabel = number_format($posRatio, 0) . '% Positive';
        } elseif ($posRatio >= 60) {
            $badgeBg    = '#4a3a00';
            $badgeText  = '#f0c040';
            $badgeLabel = number_format($posRatio, 0) . '% Mixed';
        } else {
            $badgeBg    = '#4a0000';
            $badgeText  = '#f04040';
            $badgeLabel = number_format($posRatio, 0) . '% Negative';
        }

        // Price display
        if ($price === null) {
            $priceLabel = '';
        } elseif ($price == 0) {
            $priceLabel = 'Free';
        } else {
            $priceLabel = '$' . number_format($price, 2);
        }

        $href = $appId ? route('games.show', ['app_id' => $appId]) : '#';
    @endphp

    <a href="{{ $href }}"
       class="group block rounded-lg overflow-hidden transition-transform duration-150 hover:-translate-y-0.5 focus:outline-none focus:ring-2 focus:ring-offset-2"
       style="background-color: var(--bg-card); border: 1px solid var(--border-color); text-decoration: none;"
       onmouseover="this.style.borderColor='#1a9fff';"
       onmouseout="this.style.borderColor='var(--border-color)';"
       aria-label="View details for {{ $title }}">

        {{-- Game image header --}}
        <div class="h-36 w-full relative overflow-hidden">
            <img
                src="{{ $game['image_url'] ?? asset('images/game-placeholder.svg') }}"
                alt="{{ $title }}"
                class="w-full h-full object-cover"
                onerror="this.src='{{ asset('images/game-placeholder.svg') }}'"
                loading="lazy"
            />
            {{-- Price badge (top-right, above image) --}}
            @if ($priceLabel)
                <span class="absolute top-2 right-2 text-xs font-bold px-2 py-0.5 rounded"
                      style="background-color: #1a9fff; color: #ffffff;">
                    {{ $priceLabel }}
                </span>
            @endif
        </div>

        {{-- Card body --}}
        <div class="p-3">
            {{-- Title --}}
            <h3 class="text-sm font-semibold leading-snug mb-1 line-clamp-2 transition-colors duration-150"
                style="color: var(--text-primary);"
                onmouseover="this.style.color='var(--accent)'"
                onmouseout="this.style.color='var(--text-primary)'"
                >
                {{ $title }}
            </h3>

            {{-- Positive ratio badge --}}
            @if ($posRatio !== null)
                <span class="inline-block px-2 py-0.5 rounded text-xs font-medium mb-2"
                      style="background-color: {{ $badgeBg }}; color: {{ $badgeText }};">
                    {{ $badgeLabel }}
                </span>
            @endif

            {{-- Tag pills (show up to 3) --}}
            @if (!empty($tags))
                <div class="flex flex-wrap gap-1 mt-1" aria-label="Tags">
                    @foreach (array_slice($tags, 0, 3) as $tag)
                        <span class="px-2 py-0.5 rounded-full text-xs"
                              style="background-color: var(--border-color); color: var(--text-dim);">
                            {{ is_array($tag) ? ($tag['description'] ?? '') : $tag }}
                        </span>
                    @endforeach
                </div>
            @endif

            {{-- Play / Buy button --}}
            @if ($appId)
                <div class="mt-3 flex items-center gap-2" onclick="event.preventDefault(); event.stopPropagation();">
                    @if (in_array($appId, $interactedIds))
                        <span class="px-3 py-1 rounded text-xs font-semibold" style="background-color: #1a3a1a; color: #4caf50; border: 1px solid #2e5e2e;">✓ In Library</span>
                    @else
                        @auth
                            <button
                                type="button"
                                data-app-id="{{ $appId }}"
                                data-action="{{ $price == 0 ? 'play' : 'buy' }}"
                                onclick="recordInteraction(this)"
                                class="px-3 py-1 rounded text-xs font-semibold transition-opacity duration-150 hover:opacity-80 focus:outline-none focus:ring-2 focus:ring-offset-1"
                                style="{{ $price == 0
                                    ? 'background-color: #4c6b22; color: #c6d4df;'
                                    : 'background-color: #1a5276; color: #c6d4df;' }}"
                                aria-label="{{ $price == 0 ? 'Play' : 'Buy' }} {{ $title }}">
                                {{ $price == 0 ? '▶ Play' : '🛒 Buy' }}
                            </button>
                            <span class="text-xs interaction-msg" style="color: #57cbde;" aria-live="polite"></span>
                        @else
                            <a href="{{ route('login') }}"
                               class="px-3 py-1 rounded text-xs font-semibold transition-opacity duration-150 hover:opacity-80"
                               style="{{ $price == 0
                                   ? 'background-color: #4c6b22; color: #c6d4df;'
                                   : 'background-color: #1a5276; color: #c6d4df;' }}"
                               aria-label="Log in to {{ $price == 0 ? 'play' : 'buy' }} {{ $title }}">
                                {{ $price == 0 ? '▶ Play' : '🛒 Buy' }}
                            </a>
                        @endauth
                    @endif
                </div>
            @endif
        </div>
    </a>
@endif
