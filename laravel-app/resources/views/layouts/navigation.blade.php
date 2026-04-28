<nav x-data="{ open: false, searchQuery: '' }" style="background-color: var(--bg-nav); border-bottom: 1px solid var(--border-color);">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex items-center justify-between h-16">

            {{-- Left: Logo + primary nav links --}}
            <div class="flex items-center space-x-6">

                {{-- Logo --}}
                <a href="{{ route('home') }}" class="flex items-center space-x-2 shrink-0" aria-label="GameHub Home">
                    <svg class="h-8 w-8" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                        <circle cx="16" cy="16" r="15" fill="#1a9fff" opacity="0.15" stroke="#1a9fff" stroke-width="1.5"/>
                        <path d="M10 16h12M16 10v12" stroke="#1a9fff" stroke-width="2.5" stroke-linecap="round"/>
                        <circle cx="16" cy="16" r="3" fill="#1a9fff"/>
                    </svg>
                    <span class="text-lg font-bold tracking-wide hidden sm:inline" style="color: #1a9fff;">
                        {{ config('app.name', 'GameHub') }}
                    </span>
                </a>

                {{-- Desktop nav links --}}
                <div class="hidden md:flex items-center space-x-1">
                    <a href="{{ route('home') }}"
                       class="px-3 py-2 rounded text-sm font-medium transition-colors duration-150
                              {{ request()->routeIs('home') ? 'text-white' : 'hover:text-white' }}"
                       style="{{ request()->routeIs('home') ? 'color: #1a9fff;' : 'color: var(--text-dim);' }}"
                       aria-current="{{ request()->routeIs('home') ? 'page' : 'false' }}">
                        Home
                    </a>
                    <a href="{{ route('browse.index') }}"
                       class="px-3 py-2 rounded text-sm font-medium transition-colors duration-150
                              {{ request()->routeIs('browse.index') ? 'text-white' : 'hover:text-white' }}"
                       style="{{ request()->routeIs('browse.index') ? 'color: #1a9fff;' : 'color: var(--text-dim);' }}"
                       aria-current="{{ request()->routeIs('browse.index') ? 'page' : 'false' }}">
                        Browse
                    </a>
                    @auth
                        <a href="{{ route('recommendations.index') }}"
                           class="px-3 py-2 rounded text-sm font-medium transition-colors duration-150
                                  {{ request()->routeIs('recommendations.index') ? 'text-white' : 'hover:text-white' }}"
                           style="{{ request()->routeIs('recommendations.index') ? 'color: #1a9fff;' : 'color: var(--text-dim);' }}"
                           aria-current="{{ request()->routeIs('recommendations.index') ? 'page' : 'false' }}">
                            My Recommendations
                        </a>
                        <a href="{{ route('history.index') }}"
                           class="px-3 py-2 rounded text-sm font-medium transition-colors duration-150
                                  {{ request()->routeIs('history.index') ? 'text-white' : 'hover:text-white' }}"
                           style="{{ request()->routeIs('history.index') ? 'color: #1a9fff;' : 'color: var(--text-dim);' }}"
                           aria-current="{{ request()->routeIs('history.index') ? 'page' : 'false' }}">
                            History
                        </a>
                        <a href="{{ route('library.index') }}"
                           class="px-3 py-2 rounded text-sm font-medium transition-colors duration-150
                                  {{ request()->routeIs('library.index') ? 'text-white' : 'hover:text-white' }}"
                           style="{{ request()->routeIs('library.index') ? 'color: #1a9fff;' : 'color: var(--text-dim);' }}"
                           aria-current="{{ request()->routeIs('library.index') ? 'page' : 'false' }}">
                            Library
                        </a>
                    @endauth
                </div>
            </div>

            {{-- Centre: Search bar (desktop) --}}
            <div class="hidden md:flex flex-1 max-w-md mx-6">
                <form action="{{ route('games.search') }}" method="GET" role="search" class="w-full flex">
                    <label for="nav-search" class="sr-only">Search games</label>
                    <div class="relative w-full">
                        <div class="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none" aria-hidden="true">
                            <svg class="h-4 w-4" style="color: var(--text-dim);" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                      d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z"/>
                            </svg>
                        </div>
                        <input id="nav-search"
                               type="search"
                               name="q"
                               value="{{ request('q') }}"
                               placeholder="Search games…"
                               autocomplete="off"
                               class="w-full pl-9 pr-4 py-2 rounded text-sm border focus:outline-none focus:ring-2 transition-colors duration-150"
                               style="background-color: #2a475e; border-color: #3d6680; color: var(--text-primary);
                                      placeholder-color: #8f98a0;"
                               aria-label="Search games">
                    </div>
                    <button type="submit"
                            class="ml-2 px-4 py-2 rounded text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2"
                            style="background-color: #1a9fff; color: #ffffff;"
                            onmouseover="this.style.backgroundColor='#66c0f4'"
                            onmouseout="this.style.backgroundColor='#1a9fff'">
                        Search
                    </button>
                </form>
            </div>

            {{-- Right: Auth controls (desktop) --}}
            <div class="hidden md:flex items-center space-x-3">
                {{-- Theme toggle --}}
                <button
                    id="theme-toggle"
                    type="button"
                    onclick="ThemeManager.toggle()"
                    aria-label="Toggle theme"
                    tabindex="0"
                    class="p-2 rounded focus:outline-none focus:ring-2 focus:ring-offset-1 transition-colors duration-150"
                    style="color: var(--text-dim);"
                    onmouseover="this.style.color='var(--text-primary)'"
                    onmouseout="this.style.color='var(--text-dim)'">
                    <span id="theme-icon-sun" aria-hidden="true">☀️</span>
                    <span id="theme-icon-moon" class="hidden" aria-hidden="true">🌙</span>
                </button>
                @auth
                    <span class="text-sm" style="color: var(--text-dim);">{{ Auth::user()->name }}</span>
                    <form method="POST" action="{{ route('logout') }}">
                        @csrf
                        <button type="submit"
                                class="px-3 py-1.5 rounded text-sm font-medium border transition-colors duration-150 focus:outline-none focus:ring-2"
                                style="border-color: var(--border-color); color: var(--text-dim);"
                                onmouseover="this.style.color='var(--text-primary)'; this.style.borderColor='var(--text-dim)';"
                                onmouseout="this.style.color='var(--text-dim)'; this.style.borderColor='var(--border-color)';">
                            Log Out
                        </button>
                    </form>
                @else
                    <a href="{{ route('login') }}"
                       class="px-4 py-1.5 rounded text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2"
                       style="background-color: #1a9fff; color: #ffffff;"
                       onmouseover="this.style.backgroundColor='#66c0f4'"
                       onmouseout="this.style.backgroundColor='#1a9fff'">
                        Sign In
                    </a>
                    <a href="{{ route('register') }}"
                       class="px-4 py-1.5 rounded text-sm font-medium border transition-colors duration-150 focus:outline-none focus:ring-2"
                       style="border-color: var(--border-color); color: var(--text-dim);"
                       onmouseover="this.style.color='var(--text-primary)'; this.style.borderColor='var(--text-dim)';"
                       onmouseout="this.style.color='var(--text-dim)'; this.style.borderColor='var(--border-color)';">
                        Register
                    </a>
                @endauth
            </div>

            {{-- Mobile: hamburger --}}
            <div class="flex items-center md:hidden">
                <button @click="open = !open"
                        class="p-2 rounded focus:outline-none focus:ring-2"
                        style="color: var(--text-dim);"
                        aria-label="Toggle navigation menu"
                        :aria-expanded="open">
                    <svg class="h-6 w-6" stroke="currentColor" fill="none" viewBox="0 0 24 24" aria-hidden="true">
                        <path :class="{'hidden': open, 'inline-flex': !open}" class="inline-flex"
                              stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                              d="M4 6h16M4 12h16M4 18h16"/>
                        <path :class="{'hidden': !open, 'inline-flex': open}" class="hidden"
                              stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                              d="M6 18L18 6M6 6l12 12"/>
                    </svg>
                </button>
            </div>

        </div>
    </div>

    {{-- Mobile menu --}}
    <div :class="{'block': open, 'hidden': !open}" class="hidden md:hidden border-t" style="border-color: var(--border-color);">

        {{-- Mobile search --}}
        <div class="px-4 pt-3 pb-2">
            <form action="{{ route('games.search') }}" method="GET" role="search">
                <label for="mobile-search" class="sr-only">Search games</label>
                <div class="flex">
                    <input id="mobile-search"
                           type="search"
                           name="q"
                           value="{{ request('q') }}"
                           placeholder="Search games…"
                           class="flex-1 px-3 py-2 rounded-l text-sm border-y border-l focus:outline-none"
                           style="background-color: #2a475e; border-color: #3d6680; color: var(--text-primary);"
                           aria-label="Search games">
                    <button type="submit"
                            class="px-4 py-2 rounded-r text-sm font-medium"
                            style="background-color: #1a9fff; color: #ffffff;">
                        Go
                    </button>
                </div>
            </form>
        </div>

        {{-- Mobile nav links --}}
        <div class="px-2 pt-1 pb-3 space-y-1">
            <a href="{{ route('home') }}"
               class="block px-3 py-2 rounded text-sm font-medium transition-colors duration-150"
               style="{{ request()->routeIs('home') ? 'color: #1a9fff; background-color: #1e2d3d;' : 'color: var(--text-dim);' }}">
                Home
            </a>
            <a href="{{ route('browse.index') }}"
               class="block px-3 py-2 rounded text-sm font-medium transition-colors duration-150"
               style="{{ request()->routeIs('browse.index') ? 'color: #1a9fff; background-color: #1e2d3d;' : 'color: var(--text-dim);' }}">
                Browse
            </a>
            @auth
                <a href="{{ route('recommendations.index') }}"
                   class="block px-3 py-2 rounded text-sm font-medium transition-colors duration-150"
                   style="{{ request()->routeIs('recommendations.index') ? 'color: #1a9fff; background-color: #1e2d3d;' : 'color: var(--text-dim);' }}">
                    My Recommendations
                </a>
                <a href="{{ route('history.index') }}"
                   class="block px-3 py-2 rounded text-sm font-medium transition-colors duration-150"
                   style="{{ request()->routeIs('history.index') ? 'color: #1a9fff; background-color: #1e2d3d;' : 'color: var(--text-dim);' }}">
                    History
                </a>
                <a href="{{ route('library.index') }}"
                   class="block px-3 py-2 rounded text-sm font-medium transition-colors duration-150"
                   style="{{ request()->routeIs('library.index') ? 'color: #1a9fff; background-color: #1e2d3d;' : 'color: var(--text-dim);' }}">
                    Library
                </a>
            @endauth
        </div>

        {{-- Mobile auth --}}
        <div class="px-4 pt-3 pb-4 border-t" style="border-color: var(--border-color);">
            {{-- Mobile theme toggle --}}
            <div class="flex items-center justify-between mb-3">
                <span class="text-sm" style="color: var(--text-dim);">Theme</span>
                <button
                    id="theme-toggle-mobile"
                    type="button"
                    onclick="ThemeManager.toggle()"
                    aria-label="Toggle theme"
                    tabindex="0"
                    class="p-2 rounded focus:outline-none focus:ring-2 focus:ring-offset-1 transition-colors duration-150"
                    style="color: var(--text-dim);"
                    onmouseover="this.style.color='var(--text-primary)'"
                    onmouseout="this.style.color='var(--text-dim)'">
                    <span id="theme-icon-sun-mobile" aria-hidden="true">☀️</span>
                    <span id="theme-icon-moon-mobile" class="hidden" aria-hidden="true">🌙</span>
                </button>
            </div>
            @auth
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium" style="color: var(--text-primary);">{{ Auth::user()->name }}</p>
                        <p class="text-xs" style="color: var(--text-dim);">{{ Auth::user()->email }}</p>
                    </div>
                    <form method="POST" action="{{ route('logout') }}">
                        @csrf
                        <button type="submit"
                                class="px-3 py-1.5 rounded text-sm border"
                                style="border-color: var(--border-color); color: var(--text-dim);">
                            Log Out
                        </button>
                    </form>
                </div>
            @else
                <div class="flex space-x-3">
                    <a href="{{ route('login') }}"
                       class="flex-1 text-center px-4 py-2 rounded text-sm font-medium"
                       style="background-color: #1a9fff; color: #ffffff;">
                        Sign In
                    </a>
                    <a href="{{ route('register') }}"
                       class="flex-1 text-center px-4 py-2 rounded text-sm font-medium border"
                       style="border-color: var(--border-color); color: var(--text-dim);">
                        Register
                    </a>
                </div>
            @endauth
        </div>

    </div>
</nav>
