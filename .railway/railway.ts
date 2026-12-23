// Railway settings for this repository. Railway does not read this file during a deploy:
// after changing it, run `railway config plan`, read the plan, then `railway config apply`
// (needs `npm install railway`). Variables are not managed here and are never read or written.
// Two Railway projects run from this repository, "Hermit App" and "Felixa Master".
// The linked project decides which one a plan is for.
import { defineRailway, github, project, service, volume } from "railway/iac";

export const partial = "Felixa-Hermit";

const shared = {
  source: github("FelixaHealth/Felixa-Hermit", { branch: "hermit-master", checkSuites: false }),
  build: { buildEnvironment: "V3" as const, builder: "DOCKERFILE" as const, dockerfilePath: "Dockerfile" },
  healthcheck: "/healthz",
  healthcheckTimeout: 120,
  deploy: { restartPolicyType: "ON_FAILURE" as const, restartPolicyMaxRetries: 5 },
  replicas: { "europe-west4-drams3a": 1 },
};

export default defineRailway((ctx) => {
  if (ctx.projectName === "Hermit App") {
    const hermit = service("Felixa-Hermit", {
      ...shared,
      domains: ["www.felixahealth.com"],
      networking: { privateNetworkEndpoint: "felixa-hermit" },
    });
    return project("Hermit App", { variables: { managed: false }, resources: [hermit] });
  }
  if (ctx.projectName === "Felixa Master") {
    // The master keeps its records on this volume. Never remove it from this file.
    const records = volume("felixa-hermit-volume", {
      alerts: { usage: { "100": {}, "80": {}, "95": {} } },
      allowOnlineResize: true,
      region: "europe-west4-drams3a",
      sizeMB: 5000,
    });
    const master = service("Felixa Master", {
      ...shared,
      domains: [{ domain: "app.felixahealth.com", port: 8810 }],
      networking: { privateNetworkEndpoint: "felixa-hermit" },
      volumeMounts: { "/data": records },
    });
    return project("Felixa Master", { variables: { managed: false }, resources: [master, records] });
  }
  throw new Error(`No settings here for the Railway project "${ctx.projectName}"`);
});
