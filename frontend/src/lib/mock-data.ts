import {
  Activity,
  Boxes,
  ShieldAlert,
  Target,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

export type TrendDirection = "up" | "down";
export type AlertSeverity = "Low" | "Medium" | "High";
export type InventoryStatus = "In Stock" | "Low" | "Critical";
export type SupplierStatus = "Stable" | "Watch" | "Critical";
export type RiskImpact = "Low" | "Medium" | "High";

export type DashboardStat = {
  title: string;
  value: string;
  delta: string;
  trend: TrendDirection;
  description: string;
  icon: LucideIcon;
};

export type InventoryValuePoint = {
  month: string;
  inventoryValue: number;
  protectedValue: number;
};

export type ReorderVolumePoint = {
  sku: string;
  volume: number;
};

export type RecentAlert = {
  sku: string;
  category: string;
  alertType: string;
  severity: AlertSeverity;
  timestamp: string;
};

export type InventoryRow = {
  skuId: string;
  productName: string;
  category: string;
  warehouse: string;
  currentStock: number;
  reorderPoint: number;
  leadTimeDays: number;
  status: InventoryStatus;
};

export type ReorderSuggestion = {
  skuId: string;
  supplier: string;
  suggestedUnits: number;
  eta: string;
  priority: "Priority 1" | "Priority 2" | "Priority 3";
};

export type SupplierSummary = {
  title: string;
  value: string;
  subtitle: string;
  icon: LucideIcon;
};

export type SupplierRow = {
  supplierName: string;
  region: string;
  riskScore: number;
  onTimeDelivery: number;
  leadTimeVariance: string;
  status: SupplierStatus;
};

export type RiskFactor = {
  label: string;
  detail: string;
  impact: RiskImpact;
};

export const dashboardStats: DashboardStat[] = [
  {
    title: "Total SKUs",
    value: "1,248",
    delta: "+6.4%",
    trend: "up",
    description: "vs previous quarter",
    icon: Boxes,
  },
  {
    title: "Low Stock Alerts",
    value: "37",
    delta: "-12.1%",
    trend: "down",
    description: "week over week",
    icon: TriangleAlert,
  },
  {
    title: "Suppliers at Risk",
    value: "14",
    delta: "+9.8%",
    trend: "up",
    description: "new watchlist adds",
    icon: ShieldAlert,
  },
  {
    title: "Forecast Accuracy %",
    value: "93.2%",
    delta: "+2.3%",
    trend: "up",
    description: "model confidence lift",
    icon: Target,
  },
];

export const inventoryValueSeries: InventoryValuePoint[] = [
  { month: "Jan", inventoryValue: 12.4, protectedValue: 11.8 },
  { month: "Feb", inventoryValue: 12.9, protectedValue: 12.2 },
  { month: "Mar", inventoryValue: 13.7, protectedValue: 12.8 },
  { month: "Apr", inventoryValue: 13.1, protectedValue: 12.6 },
  { month: "May", inventoryValue: 14.3, protectedValue: 13.2 },
  { month: "Jun", inventoryValue: 15.1, protectedValue: 14.1 },
];

export const reorderVolumeSeries: ReorderVolumePoint[] = [
  { sku: "SKU-1042", volume: 920 },
  { sku: "SKU-2218", volume: 860 },
  { sku: "SKU-3411", volume: 810 },
  { sku: "SKU-5920", volume: 768 },
  { sku: "SKU-6722", volume: 702 },
  { sku: "SKU-1184", volume: 688 },
  { sku: "SKU-9001", volume: 655 },
  { sku: "SKU-4451", volume: 611 },
  { sku: "SKU-5300", volume: 598 },
  { sku: "SKU-7195", volume: 563 },
];

export const recentAlerts: RecentAlert[] = [
  { sku: "SKU-1042", category: "Semiconductors", alertType: "Demand Spike", severity: "High", timestamp: "2026-04-15 09:12" },
  { sku: "SKU-3411", category: "Industrial Sensors", alertType: "Supplier Risk", severity: "High", timestamp: "2026-04-15 08:48" },
  { sku: "SKU-2218", category: "Packaging", alertType: "Lead Time Drift", severity: "Medium", timestamp: "2026-04-15 08:10" },
  { sku: "SKU-9001", category: "Chemicals", alertType: "Low Coverage", severity: "Medium", timestamp: "2026-04-15 07:45" },
  { sku: "SKU-1184", category: "Assemblies", alertType: "Reorder Trigger", severity: "Low", timestamp: "2026-04-15 07:05" },
  { sku: "SKU-5300", category: "Mechanical Parts", alertType: "Warehouse Transfer", severity: "Low", timestamp: "2026-04-15 06:51" },
];

export const inventoryCategories = [
  "All Categories",
  "Semiconductors",
  "Industrial Sensors",
  "Packaging",
  "Chemicals",
  "Assemblies",
];

export const inventoryWarehouses = [
  "All Warehouses",
  "APAC Hub",
  "EU Central",
  "North America East",
  "North America West",
];

export const inventoryStatuses = ["All Statuses", "In Stock", "Low", "Critical"];

export const inventoryRows: InventoryRow[] = [
  { skuId: "SKU-1042", productName: "Power Control IC", category: "Semiconductors", warehouse: "APAC Hub", currentStock: 1200, reorderPoint: 1800, leadTimeDays: 21, status: "Critical" },
  { skuId: "SKU-2218", productName: "Transit Shock Sensor", category: "Industrial Sensors", warehouse: "EU Central", currentStock: 2450, reorderPoint: 2200, leadTimeDays: 14, status: "In Stock" },
  { skuId: "SKU-3411", productName: "Optical Positioning Module", category: "Industrial Sensors", warehouse: "North America East", currentStock: 980, reorderPoint: 1500, leadTimeDays: 18, status: "Low" },
  { skuId: "SKU-5920", productName: "Cold Chain Smart Label", category: "Packaging", warehouse: "North America West", currentStock: 3100, reorderPoint: 2600, leadTimeDays: 9, status: "In Stock" },
  { skuId: "SKU-6722", productName: "Composite Valve Core", category: "Assemblies", warehouse: "EU Central", currentStock: 760, reorderPoint: 1200, leadTimeDays: 16, status: "Low" },
  { skuId: "SKU-1184", productName: "Reactive Resin Mix", category: "Chemicals", warehouse: "APAC Hub", currentStock: 540, reorderPoint: 900, leadTimeDays: 24, status: "Critical" },
  { skuId: "SKU-9001", productName: "Precision Bearing Set", category: "Mechanical Parts", warehouse: "North America East", currentStock: 1580, reorderPoint: 1700, leadTimeDays: 11, status: "Low" },
  { skuId: "SKU-4451", productName: "High Density Connector", category: "Semiconductors", warehouse: "North America West", currentStock: 4200, reorderPoint: 3100, leadTimeDays: 13, status: "In Stock" },
  { skuId: "SKU-5300", productName: "Protective Film Roll", category: "Packaging", warehouse: "EU Central", currentStock: 2700, reorderPoint: 2300, leadTimeDays: 7, status: "In Stock" },
  { skuId: "SKU-7195", productName: "Thermal Diffusion Plate", category: "Assemblies", warehouse: "APAC Hub", currentStock: 880, reorderPoint: 1400, leadTimeDays: 19, status: "Low" },
  { skuId: "SKU-8044", productName: "Nano Coating Compound", category: "Chemicals", warehouse: "North America West", currentStock: 430, reorderPoint: 750, leadTimeDays: 20, status: "Critical" },
  { skuId: "SKU-2664", productName: "Robotic Actuator Core", category: "Mechanical Parts", warehouse: "North America East", currentStock: 1960, reorderPoint: 1600, leadTimeDays: 15, status: "In Stock" },
  { skuId: "SKU-8872", productName: "Embedded Signal Board", category: "Semiconductors", warehouse: "EU Central", currentStock: 1340, reorderPoint: 1900, leadTimeDays: 17, status: "Low" },
];

export const reorderSuggestions: ReorderSuggestion[] = [
  { skuId: "SKU-1042", supplier: "Helios Components", suggestedUnits: 4800, eta: "17 days", priority: "Priority 1" },
  { skuId: "SKU-1184", supplier: "NovaChem Materials", suggestedUnits: 2200, eta: "21 days", priority: "Priority 1" },
  { skuId: "SKU-3411", supplier: "Vector Precision", suggestedUnits: 1600, eta: "12 days", priority: "Priority 2" },
  { skuId: "SKU-7195", supplier: "Atlas Fabrication", suggestedUnits: 1400, eta: "15 days", priority: "Priority 3" },
];

export const supplierSummary: SupplierSummary[] = [
  { title: "Total Suppliers", value: "148", subtitle: "active in monitored network", icon: Boxes },
  { title: "High Risk", value: "12", subtitle: "requiring immediate review", icon: TriangleAlert },
  { title: "Under Review", value: "19", subtitle: "open mitigation workflows", icon: Activity },
];

export const supplierRows: SupplierRow[] = [
  { supplierName: "Helios Components", region: "Taiwan", riskScore: 82, onTimeDelivery: 89, leadTimeVariance: "+4.2d", status: "Critical" },
  { supplierName: "Vector Precision", region: "Germany", riskScore: 58, onTimeDelivery: 94, leadTimeVariance: "+1.1d", status: "Watch" },
  { supplierName: "Atlas Fabrication", region: "Mexico", riskScore: 34, onTimeDelivery: 97, leadTimeVariance: "-0.4d", status: "Stable" },
  { supplierName: "NovaChem Materials", region: "Singapore", riskScore: 76, onTimeDelivery: 91, leadTimeVariance: "+3.5d", status: "Critical" },
  { supplierName: "Summit Industrial", region: "United States", riskScore: 29, onTimeDelivery: 98, leadTimeVariance: "-0.8d", status: "Stable" },
  { supplierName: "BlueHarbor Packaging", region: "Vietnam", riskScore: 63, onTimeDelivery: 92, leadTimeVariance: "+2.0d", status: "Watch" },
  { supplierName: "Ion Circuitry", region: "South Korea", riskScore: 47, onTimeDelivery: 95, leadTimeVariance: "+0.9d", status: "Watch" },
  { supplierName: "Northforge Metals", region: "Canada", riskScore: 25, onTimeDelivery: 99, leadTimeVariance: "-1.2d", status: "Stable" },
];

export const riskFactors: RiskFactor[] = [
  { label: "Port Congestion", detail: "APAC lane congestion is elevating lead times for semiconductor suppliers.", impact: "High" },
  { label: "Labor Disruption", detail: "Negotiation activity near one supplier cluster is increasing operational uncertainty.", impact: "High" },
  { label: "Weather Exposure", detail: "Tropical weather systems are affecting two inbound logistics corridors.", impact: "Medium" },
  { label: "Quality Drift", detail: "Inspection failures rose over the past three receiving cycles for resin inputs.", impact: "Medium" },
  { label: "Capacity Recovery", detail: "North American suppliers continue to recover, reducing overall downstream volatility.", impact: "Low" },
];
