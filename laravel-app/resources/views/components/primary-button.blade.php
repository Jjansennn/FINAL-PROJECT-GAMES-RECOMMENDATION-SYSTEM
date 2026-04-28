<button {{ $attributes->merge(['type' => 'submit', 'class' => 'inline-flex items-center px-4 py-2 bg-[#1a9fff] border border-transparent rounded-md font-semibold text-xs text-white uppercase tracking-widest hover:bg-[#1587d9] focus:bg-[#1587d9] active:bg-[#1070b8] focus:outline-none focus:ring-2 focus:ring-[#1a9fff] focus:ring-offset-2 focus:ring-offset-[#1e2d3d] transition ease-in-out duration-150']) }}>
    {{ $slot }}
</button>
