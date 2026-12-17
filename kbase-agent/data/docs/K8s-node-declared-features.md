# Kubernetes · 节点声明式特性

Kubernetes 节点使用 _声明式特性_ 来报告特定功能的可用性，包括新功能和特性门控功能。kube-scheduler 通过 NodeDeclaredFeatures 插件，确保 Pod 只被调度到明确支持该 Pod 所需特性的节点上。此外，NodeDeclaredFeatureValidator 准入控制器会根据节点的声明式特性验证 Pod 更新。

这一机制帮助管理版本偏移并改善集群稳定性，尤其是集群在升级期间或集群处于混合版本环境时，这些情况下各个节点可能没有都启用相同的特性。这是为 Kubernetes 特性开发人员准备的，用于引入新的节点级特性并在后台运行；部署 Pod 的应用程序开发人员无需直接与此框架交互。

## 工作原理

声明特性（declared feature）是节点在 Node 对象的 .status.declaredFeatures 字段中列出的字符串。每个可声明特性都标识了一个仍在 Kubernetes 特性各阶段之间演进的节点级特性。

自定义调度器同样可以利用 .status.declaredFeatures 字段来确保执行类似的约束。

## 声明特性的示例

在调度该 Pod 时，kube-scheduler 只考虑在 .status.declaredFeatures 中列出 RestartAllContainersOnContainerExits 的节点。在只有部分节点启用了该特性门控的集群中（例如集群升级进行到一半时），这样可以避免将 Pod 分配到 kubelet 会忽略该重启规则的节点上。

声明特性也用于管控对运行中 Pod 的更新。例如，InPlacePodVerticalScalingInitContainers 声明特性表示节点支持就地调整 Init 容器的大小。如果尝试调整运行中 Pod 中某个 Init 容器的大小，除非运行该 Pod 的节点声明了此特性，否则 NodeDeclaredFeatureValidator 准入控制器将拒绝此次更新。
