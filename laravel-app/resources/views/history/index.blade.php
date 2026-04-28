<x-app-layout>
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">

        {{-- Page title --}}
        <h1 class="text-2xl font-bold mb-6" style="color: var(--text-primary);">My Game History</h1>

        {{-- Session error flash (API unavailability) --}}
        @if (session('error'))
            <div class="mb-6 px-4 py-3 rounded text-sm"
                 style="background-color: #2c1a1a; border: 1px solid #c0392b; color: #e74c3c;"
                 role="alert">
                {{ session('error') }}
            </div>
        @endif

        {{-- Total count badge --}}
        <div class="mb-4">
            <span class="inline-block px-3 py-1 rounded-full text-sm font-medium"
                  style="background-color: var(--bg-card); border: 1px solid var(--border-color); color: var(--text-primary);">
                {{ $total }} game{{ $total !== 1 ? 's' : '' }} in your history
            </span>
        </div>

        {{-- CTA banner: shown when user has history --}}
        @if ($total > 0)
            <div class="mb-6 px-4 py-3 rounded-lg text-sm flex items-center justify-between flex-wrap gap-3"
                 style="background-color: #1a3a5c; border: 1px solid #1a9fff; color: var(--text-primary);"
                 role="status">
                <span>🎮 See recommendations based on your history</span>
                <a href="{{ route('recommendations.index') }}"
                   class="inline-block px-4 py-1.5 rounded text-sm font-medium transition-colors duration-150"
                   style="background-color: #1a9fff; color: #ffffff;"
                   onmouseover="this.style.backgroundColor='#66c0f4'"
                   onmouseout="this.style.backgroundColor='#1a9fff'">
                    My Recommendations
                </a>
            </div>
        @endif

        {{-- Filter tabs --}}
        <div class="flex flex-wrap gap-1 mb-6 border-b" style="border-color: var(--border-color);" role="tablist" aria-label="History filters">
            @php
                $tabs = [
                    'all'  => ['label' => 'All',    'href' => route('history.index')],
                    'play' => ['label' => 'Played', 'href' => route('history.index', ['action' => 'play'])],
                    'buy'  => ['label' => 'Bought', 'href' => route('history.index', ['action' => 'buy'])],
                ];
            @endphp

            @foreach ($tabs as $key => $tab)
                <a href="{{ $tab['href'] }}"
                   class="px-4 py-2 text-sm font-medium transition-colors duration-150 -mb-px
                          {{ $activeFilter === $key ? 'border-b-2' : '' }}"
                   style="{{ $activeFilter === $key
                       ? 'color: #1a9fff; border-color: #1a9fff;'
                       : 'color: var(--text-dim);' }}"
                   role="tab"
                   aria-selected="{{ $activeFilter === $key ? 'true' : 'false' }}"
                   aria-current="{{ $activeFilter === $key ? 'page' : 'false' }}">
                    {{ $tab['label'] }}
                </a>
            @endforeach
        </div>

        {{-- History list --}}
        @if (!empty($history))
            <div class="space-y-3">
                @foreach ($history as $item)
                    @php
                        $isPlay   = ($item['action'] ?? '') === 'play';
                        $badgeColor = $isPlay ? '#57cbde' : '#1a9fff';
                        $badgeBg    = $isPlay ? '#0d2a30' : '#0d1f3c';
                        $badgeLabel = $isPlay ? 'Played' : 'Bought';
                        $timestamp  = \Carbon\Carbon::parse($item['timestamp'] ?? now())->format('d M Y, H:i');
                        $appId      = $item['app_id'] ?? null;
                        $title      = $item['title'] ?? ('Game #' . $appId);
                    @endphp

                    <div class="flex items-center justify-between px-4 py-3 rounded-lg"
                         style="background-color: var(--bg-card); border: 1px solid var(--border-color);">

                        {{-- Left: title + badge --}}
                        <div class="flex items-center gap-3 min-w-0">
                            <span class="inline-block px-2 py-0.5 rounded text-xs font-semibold shrink-0"
                                  style="background-color: {{ $badgeBg }}; color: {{ $badgeColor }}; border: 1px solid {{ $badgeColor }};">
                                {{ $badgeLabel }}
                            </span>
                            @if ($appId)
                                <a href="/games/{{ $appId }}"
                                   class="text-sm font-medium truncate transition-colors duration-150 hover:underline"
                                   style="color: var(--text-primary);"
                                   onmouseover="this.style.color='#1a9fff'"
                                   onmouseout="this.style.color='var(--text-primary)'">
                                    {{ $title }}
                                </a>
                            @else
                                <span class="text-sm font-medium truncate" style="color: var(--text-primary);">
                                    {{ $title }}
                                </span>
                            @endif
                        </div>

                        {{-- Right: timestamp --}}
                        <span class="text-xs shrink-0 ml-4" style="color: var(--text-dim);">
                            {{ $timestamp }}
                        </span>

                    </div>
                @endforeach
            </div>

        @else
            {{-- Empty state --}}
            <div class="flex flex-col items-center justify-center py-20 text-center" role="status">
                <svg class="h-14 w-14 mb-4 opacity-30" fill="none" stroke="currentColor" viewBox="0 0 24 24"
                     aria-hidden="true" style="color: var(--text-dim);">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                          d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/>
                </svg>
                <p class="text-base font-semibold mb-2" style="color: var(--text-primary);">
                    You haven't played or bought any games yet.
                </p>
                <p class="text-sm mb-6" style="color: var(--text-dim);">
                    Start browsing to build your history.
                </p>
                <a href="{{ route('browse.index') }}"
                   class="inline-block px-6 py-2.5 rounded font-medium text-sm transition-colors duration-150"
                   style="background-color: #1a9fff; color: #ffffff;"
                   onmouseover="this.style.backgroundColor='#66c0f4'"
                   onmouseout="this.style.backgroundColor='#1a9fff'">
                    Browse Games
                </a>
            </div>
        @endif

    </div>
</x-app-layout>
