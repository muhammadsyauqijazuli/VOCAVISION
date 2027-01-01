import nextVitals from "eslint-config-next/core-web-vitals";

export default [
  ...nextVitals,
  {
    ignores: [".next/**", "node_modules/**", "src/generated/**", ".runtime/**"],
  },
  {
    rules: {
      // Keep existing effect patterns visible while migrating to the newer rules.
      "react-hooks/set-state-in-effect": "warn",
    },
  },
];
