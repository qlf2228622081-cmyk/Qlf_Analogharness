import { services, type ServiceItem } from "../data/services";

export function consultationHref(serviceId: string): string {
  return `/consultations/new?service=${encodeURIComponent(serviceId)}`;
}

export function resolveConsultationService(serviceId: string | null): ServiceItem {
  const requestedService = services.find((service) => service.id === serviceId);
  const defaultService = services.find((service) => service.id === "frontend");

  if (!defaultService) {
    throw new Error("The frontend consultation service is not configured");
  }

  return requestedService ?? defaultService;
}
