/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./ui_tremor.jsx", "./ui_magic.jsx"],
  theme: {
    extend: {
      keyframes: {
        meteor: {
          "0%": { transform: "rotate(215deg) translateX(0)", opacity: "1" },
          "70%": { opacity: "1" },
          "100%": { transform: "rotate(215deg) translateX(-500px)", opacity: "0" },
        },
        marquee: { to: { transform: "translateX(-50%)" } },
        shimmer: { to: { backgroundPosition: "-200% 0" } },
        gradient: {
          "0%,100%": { backgroundPosition: "0% 50%" },
          "50%": { backgroundPosition: "100% 50%" },
        },
        shine: { to: { backgroundPosition: "-200% center" } },
      },
    },
  },
  plugins: [],
};
