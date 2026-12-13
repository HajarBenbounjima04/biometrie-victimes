import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./client.js", () => ({
  request: vi.fn(),
  signedRequest: vi.fn(),
}));

import { request, signedRequest } from "./client.js";
import { identifySubject, validateDecision, verifySubject } from "./decisions.js";
import { listOperators, updateOperatorStatus } from "./operators.js";
import { enrollSubject, listSubjects } from "./subjects.js";

describe("API contracts", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("uses the backend multipart field names for biometrics", async () => {
    const faceFile = new File(["face"], "face.jpg", { type: "image/jpeg" });
    const fingerFile = new File(["finger"], "finger.png", { type: "image/png" });

    await enrollSubject({ faceFile, label: "test" });
    const enrollForm = signedRequest.mock.calls[0][1].body;
    expect([...enrollForm.keys()]).toEqual(["image", "label"]);

    await verifySubject({ pseudonym: "SUBJ_1", fingerFile });
    const verifyForm = signedRequest.mock.calls[1][1].body;
    expect([...verifyForm.keys()]).toEqual(["pseudonym", "fingerprint"]);

    await identifySubject({ fingerFile });
    const identifyForm = signedRequest.mock.calls[2][1].body;
    expect([...identifyForm.keys()]).toEqual(["fingerprint"]);
  });

  it("sends the OpenAPI validation field and supported operator status values", async () => {
    await validateDecision("decision-1", { outcome: "CONFIRMED" });
    expect(signedRequest).toHaveBeenCalledWith(
      "/decisions/decision-1/validate",
      { method: "POST", body: { outcome: "CONFIRMED" } }
    );

    await updateOperatorStatus("operator-1", "SUSPENDED");
    expect(signedRequest).toHaveBeenCalledWith(
      "/operators/operator-1/status",
      { method: "PATCH", body: { status: "suspended" } }
    );
  });

  it("calls the collection routes implemented by the backend", async () => {
    await listOperators();
    expect(request).toHaveBeenCalledWith("/operators/", { method: "GET" });

    await listSubjects({ limit: 10, offset: 20 });
    expect(request).toHaveBeenCalledWith("/subjects?limit=10&offset=20", { method: "GET" });
  });
});
