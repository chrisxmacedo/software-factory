import { metrics, trace } from "@opentelemetry/api";
import { getNodeAutoInstrumentations } from "@opentelemetry/auto-instrumentations-node";
import { Resource } from "@opentelemetry/resources";
import { NodeSDK } from "@opentelemetry/sdk-node";

const serviceName = process.env.OTEL_SERVICE_NAME ?? "factory-worker";

const sdk = new NodeSDK({
  resource: new Resource({ "service.name": serviceName }),
  instrumentations: [getNodeAutoInstrumentations()],
});

sdk.start();

metrics
  .getMeter(serviceName)
  .createObservableGauge("factory.errors")
  .addCallback((result) => {
    result.observe(0);
  });

const tracer = trace.getTracer(serviceName);

export function recordSpan(name: string): void {
  const span = tracer.startSpan(name);
  span.end();
}
