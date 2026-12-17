# Kubernetes · Kubernetes 组件

## 控制平面组件

kube-apiserver: 公开 Kubernetes HTTP API 的核心组件服务器。

etcd: 具备一致性和高可用性的键值存储，用于所有 API 服务器的数据存储。

kube-scheduler: 查找尚未绑定到节点的 Pod，并将每个 Pod 分配给合适的节点。

kube-controller-manager: 运行控制器来实现 Kubernetes API 行为。

cloud-controller-manager (optional): 与底层云驱动集成。

## Node 组件

kube-proxy（可选）: 维护节点上的网络规则以实现 Service 的功能。

容器运行时（Container runtime）: 负责运行容器的软件，阅读容器运行时以了解更多信息。

你的集群可能需要每个节点上运行额外的软件；例如，你可能还需要在 Linux 节点上运行 systemd 来监督本地组件。

## 架构灵活性

Kubernetes 允许灵活地部署和管理这些组件。此架构可以适应各种需求，从小型开发环境到大规模生产部署。
