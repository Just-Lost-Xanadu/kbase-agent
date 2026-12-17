# Kubernetes · 污点和容忍度

节点亲和性是 Pod 的一种属性，它使 Pod 被吸引到一类特定的节点（这可能出于一种偏好，也可能是硬性要求）。污点（Taint） 则相反——它使节点能够排斥一类特定的 Pod。

容忍度（Toleration） 是应用于 Pod 上的。容忍度允许调度器调度带有对应污点的 Pod。容忍度允许调度但并不保证调度：作为其功能的一部分，调度器也会评估其他参数。

污点和容忍度（Toleration）相互配合，可以用来避免 Pod 被分配到不合适的节点上。每个节点上都可以应用一个或多个污点，这表示对于那些不能容忍这些污点的 Pod，是不会被该节点接受的。

## 概念

给节点 node1 增加一个污点，它的键名是 key1，键值是 value1，效果是 NoSchedule。这表示只有拥有和这个污点相匹配的容忍度的 Pod 才能够被分配到 node1 这个节点。

默认的 Kubernetes 调度器在选择一个节点来运行特定的 Pod 时会考虑污点和容忍度。然而，如果你手动为一个 Pod 指定了 .spec.nodeName，那么选节点操作会绕过调度器；这个 Pod 将会绑定到你指定的节点上，即使你选择的节点上有 NoSchedule 的污点。如果这种情况发生，且节点上还设置了 NoExecute 的污点，kubelet 会将 Pod 驱逐出去，除非有适当的容忍度设置。

如果 key 为空，那么 operator 必须是 Exists，匹配所有 key 和 value。注意，同时 effect 仍然需要匹配。

NoSchedule: 除非具有匹配的容忍度规约，否则新的 Pod 不会被调度到带有污点的节点上。当前正在节点上运行的 Pod 不会被驱逐。

PreferNoSchedule: PreferNoSchedule 是“偏好”或“软性”的 NoSchedule。控制平面将尝试避免将不能容忍污点的 Pod 调度到的节点上，但不能保证完全避免。

## 数值比较运算符

除了 Equal 和 Exists 之外，你还可以使用数值比较运算符（Gt 和 Lt）来匹配具有整数值的污点。这对于基于阈值的调度非常有用，例如根据可靠性等级或 SLA 等级来匹配节点。

对于数值运算符，容忍值和污点值都必须是有效的整数。如果二者中任一个值无法被解析为整数，则此容忍度不匹配。

当你创建一个使用 Gt 或 Lt 容忍度运算符的 Pod 时，API 服务器会校验这些容忍度取值是否为有效整数。节点上的污点值在节点注册时不会被校验。如果某个节点具有非数值的污点值（例如 servicelevel.organization.example/agreed-service-level=high:NoSchedule），那么使用数值比较运算符的 Pod 将无法匹配该污点，因此也无法调度到该节点上。

## 基于污点的驱逐

在节点被排空时，节点控制器或者 kubelet 会添加带有 NoExecute 效果的相关污点。此效果被默认添加到 node.kubernetes.io/not-ready 和 node.kubernetes.io/unreachable 污点中。如果异常状态恢复正常，kubelet 或节点控制器能够移除相关的污点。

在某些情况下，当节点不可达时，API 服务器无法与节点上的 kubelet 进行通信。在与 API 服务器的通信被重新建立之前，删除 Pod 的决定无法传递到 kubelet。同时，被调度进行删除的那些 Pod 可能会继续运行在分区后的节点上。

控制面会限制向节点添加新污点的速率。这一速率限制可以管理多个节点同时不可达时（例如出现网络中断的情况），可能触发的驱逐的数量。

你可以为 Pod 设置 tolerationSeconds，以指定当节点失效或者不响应时，Pod 维系与该节点间绑定关系的时长。

Kubernetes 会自动给 Pod 添加针对 node.kubernetes.io/not-ready 和 node.kubernetes.io/unreachable 的容忍度，且配置 tolerationSeconds=300，除非用户自身或者某控制器显式设置此容忍度。

这些自动添加的容忍度意味着 Pod 可以在检测到对应的问题之一时，在 5 分钟内保持绑定在该节点上。

在 1.29 之前，节点控制器负责为节点添加污点并驱逐 Pod。自 1.29 起，基于污点的驱逐已从节点控制器中抽离，迁移为一个名为 taint-eviction-controller 的独立组件。用户如需禁用基于污点的驱逐，可在 kube-controller-manager 中设置 --controllers=-taint-eviction-controller。

## 基于节点状态添加污点

控制平面使用节点控制器自动创建与节点状况对应的、效果为 NoSchedule 的污点。

调度器在进行调度时检查污点，而不是检查节点状况。这确保节点状况不会直接影响调度。例如，如果 DiskPressure 节点状况处于活跃状态，则控制平面添加 node.kubernetes.io/disk-pressure 污点并且不会调度新的 Pod 到受影响的节点。如果 MemoryPressure 节点状况处于活跃状态，则控制平面添加 node.kubernetes.io/memory-pressure 污点。

对于新创建的 Pod，可以通过添加相应的 Pod 容忍度来忽略节点状况。控制平面还在具有除 BestEffort 之外的 QoS 类的 Pod 上添加 node.kubernetes.io/memory-pressure 容忍度。这是因为 Kubernetes 将 Guaranteed 或 Burstable QoS 类中的 Pod（甚至没有设置内存请求的 Pod）视为能够应对内存压力，而新创建的 BestEffort Pod 不会被调度到受影响的节点上。

## 设备污点与容忍度

在使用动态资源分配管理特殊硬件的集群中，管理员可以选择为单个设备设置污点，而不是为整个节点打污点。这样做的好处是，污点可以精确地作用于出现故障或需要维护的硬件。同时也支持容忍度配置，并且可以在请求设备时指定。与污点类似，容忍度会应用于共享同一分配设备的所有 Pod。
