# Kubernetes · 租约（Lease）

分布式系统通常需要租约（Lease）；租约提供了一种机制来锁定共享资源并协调集合成员之间的活动。在 Kubernetes 中，租约概念表示为 coordination.k8s.io API 组中的 Lease 对象，常用于类似节点心跳和组件级领导者选举等系统核心能力。

## 节点心跳

Kubernetes 使用 Lease API 将 kubelet 节点心跳传递到 Kubernetes API 服务器。对于每个 Node，在 kube-node-lease 名字空间中都有一个具有匹配名称的 Lease 对象。在此基础上，每个 kubelet 心跳都是对该 Lease 对象的 update 请求，更新该 Lease 的 spec.renewTime 字段。Kubernetes 控制平面使用此字段的时间戳来确定此 Node 的可用性。

## 领导者选举

Kubernetes 也使用 Lease 确保在任何给定时间某个组件只有一个实例在运行。这在高可用配置中由 kube-controller-manager 和 kube-scheduler 等控制平面组件进行使用，这些组件只应有一个实例激活运行，而其他实例待机。

## Kube 控制器管理器在退出时释放锁定

启用 ControllerManagerReleaseLeaderElectionLockOnExit 特性门后，kube-controller-manager 会在领导者切换期间主动释放其领导者选举锁，而不是等待锁的 TTL 过期。这使得新领导者能够更快地被选出，从而降低领导者切换延迟。

## API 服务器身份

从 Kubernetes v1.26 开始，每个 kube-apiserver 都使用 Lease API 将其身份发布到系统中的其他位置。虽然它本身并不是特别有用，但为客户端提供了一种机制来发现有多少个 kube-apiserver 实例正在操作 Kubernetes 控制平面。kube-apiserver 租约的存在使得未来可以在各个 kube-apiserver 之间协调新的能力。

kube-apiserver 中不再存续的已到期租约将在到期 1 小时后被新的 kube-apiserver 作为垃圾收集。

你可以通过禁用 APIServerIdentity 特性门控来禁用 API 服务器身份租约。

## 工作负载

你自己的工作负载可以定义自己使用的 Lease。例如，你可以运行自定义的控制器，让主要成员或领导者成员在其中执行其对等方未执行的操作。你定义一个 Lease，以便控制器副本可以使用 Kubernetes API 进行协调以选择或选举一个领导者。如果你使用 Lease，良好的做法是为明显关联到产品或组件的 Lease 定义一个名称。例如，如果你有一个名为 Example Foo 的组件，可以使用名为 example-foo 的 Lease。

如果集群操作员或其他终端用户可以部署一个组件的多个实例，则选择名称前缀并挑选一种机制（例如 Deployment 名称的哈希）以避免 Lease 的名称冲突。
