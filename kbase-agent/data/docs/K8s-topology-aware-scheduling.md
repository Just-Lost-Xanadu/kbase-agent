# Kubernetes · 拓扑感知的工作负载调度

拓扑感知调度（Topology-Aware Scheduling，TAS）是一种调度算法，用于为指定的 PodGroup 寻找最优的放置位置，并保证所有 Pod 都被调度到同一拓扑域中。用户可以通过修改 TAS 插件配置来适配自身的特定需求。

## 自定义插件权重和装箱资源权重

默认情况下，NodeResourcesFit 和 PodGroupPodsCount 插件具有相同的权重（默认均为 1），以在装箱策略与尽可能多调度 Pod 之间保持良好的平衡。

## 多级拓扑放置

当启用了 CompositePodGroup 特性门控和 scheduling.k8s.io/v1alpha3 API 组时，拓扑感知调度插件将其支持扩展到多级 CompositePodGroup 层次结构。在层次化调度过程中，这些插件会被 CompositePodGroup 调用。

## 候选放置方案生成

如果未指定拓扑约束，TopologyPlacement 插件将生成一个与父放置方案等价的单个候选放置方案。

类似地，如果根组未指定任何拓扑约束，插件将生成一个对应于集群中所有可用节点的单个候选放置方案。对于使用 PodGroup API 且未指定拓扑约束的单级工作负载，同样如此。
