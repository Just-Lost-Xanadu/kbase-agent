# Kubernetes · 服务（Service）

Kubernetes 中 Service 的一个关键目标是让你无需修改现有应用以使用某种不熟悉的服务发现机制。你可以在 Pod 集合中运行代码，无论该代码是为云原生环境设计的，还是被容器化的老应用。你可以使用 Service 让一组 Pod 可在网络上访问，这样客户端就能与之交互。

如果你使用 deployment 来运行你的应用，Deployment 可以动态地创建和销毁 Pod。在任何时刻，你都不知道有多少个这样的 Pod 正在工作以及它们健康与否；你可能甚至不知道如何辨别健康的 Pod。Kubernetes Pod 的创建和销毁是为了匹配集群的预期状态。Pod 是临时资源（你不应该期待单个 Pod 既可靠又耐用）。

每个 Pod 会获得属于自己的 IP 地址（Kubernetes 期待网络插件来保证这一点）。对于集群中给定的某个 Deployment，这一刻运行的 Pod 集合可能不同于下一刻运行该应用的 Pod 集合。

这就带来了一个问题：如果某组 Pod（称为“后端”）为集群内的其他 Pod（称为“前端”）集合提供功能，前端要如何发现并跟踪要连接的 IP 地址，以便其使用负载的后端组件呢？

## Kubernetes 中的 Service

Service API 是 Kubernetes 的组成部分，它是一种抽象，帮助你将 Pod 集合在网络上公开出去。每个 Service 对象定义端点的一个逻辑集合（通常这些端点就是 Pod）以及如何访问到这些 Pod 的策略。

例如，考虑一个无状态的图像处理后端，其中运行 3 个副本（Replicas）。这些副本是可互换的 —— 前端不需要关心它们调用的是哪个后端。即便构成后端集合的实际 Pod 可能会发生变化，前端客户端不应该也没必要知道这些，而且它们也不必亲自跟踪后端的状态变化。

Service 所对应的 Pod 集合通常由你定义的选择算符来确定。若想了解定义 Service 端点的其他方式，可以查阅不带选择算符的 Service。

如果你的工作负载使用 HTTP 通信，你可能会选择使用 Ingress 来控制 Web 流量如何到达该工作负载。Ingress 不是一种 Service，但它可用作集群的入口点。Ingress 能让你将路由规则整合到同一个资源内，这样你就能将工作负载的多个组件公开出去，这些组件使用同一个侦听器，但各自独立地运行在集群中。

用于 Kubernetes 的 Gateway API 能够提供 Ingress 和 Service 所不具备的一些额外能力。Gateway 是使用 CustomResourceDefinitions 实现的一系列扩展 API。你可以添加 Gateway 到你的集群中，之后就可以使用它们配置如何访问集群中运行的网络服务。

## 云原生服务发现

如果你想要在自己的应用中使用 Kubernetes API 进行服务发现，可以查询 API 服务器，寻找匹配的 EndpointSlices 对象。只要 Service 中的 Pod 集合发生变化，Kubernetes 就会为其更新 EndpointSlice。

对于非本地应用，Kubernetes 提供了在应用和后端 Pod 之间放置网络端口或负载均衡器的方法。

## 定义 Service

例如，假定有一组 Pod，每个 Pod 都在侦听 TCP 端口 9376，并且它们还被打上 app.kubernetes.io/name=MyApp 标签。你可以定义一个 Service 来发布该 TCP 侦听器。

Kubernetes 为该 Service 分配一个 IP 地址（称为 “集群 IP”），供虚拟 IP 地址机制使用。有关该机制的更多详情，请阅读虚拟 IP 和服务代理。

此 Service 的控制器不断扫描与其选择算符匹配的 Pod 集合，然后对 Service 的 EndpointSlices 集合执行必要的更新。

Service 能够将任意入站 port 映射到某个 targetPort。默认情况下，出于方便考虑，targetPort 会被设置为与 port 字段相同的值。

## 端口定义

即使在 Service 中混合使用配置名称相同的多个 Pod，各 Pod 通过不同的端口号支持相同的网络协议，此机制也可以工作。这一机制为 Service 的部署和演化提供了较高的灵活性。例如，你可以在后端软件的新版本中更改 Pod 公开的端口号，但不会影响到客户端。

由于许多 Service 需要公开多个端口，所以 Kubernetes 为同一 Service 定义多个端口。每个端口定义可以具有相同的 protocol，也可以具有不同协议。

## 没有选择算符的 Service

由于选择算符的存在，Service 的最常见用法是为 Kubernetes Pod 集合提供访问抽象，但是当与相应的 EndpointSlice 对象一起使用且没有设置选择算符时，Service 也可以为其他类型的后端提供抽象，包括在集群外运行的后端。

## 自定义 EndpointSlices

当为 Service 创建 EndpointSlice 对象时，可以为 EndpointSlice 使用任何名称。一个名字空间中的各个 EndpointSlice 都必须具有一个唯一的名称。通过在 EndpointSlice 上设置 kubernetes.io/service-name 标签可以将 EndpointSlice 链接到 Service。

端点 IP 地址必须不是：本地回路地址（IPv4 的 127.0.0.0/8、IPv6 的 ::1/128）或链路本地地址（IPv4 的 169.254.0.0/16 和 224.0.0.0/24、IPv6 的 fe80::/64）。

端点 IP 地址不能是其他 Kubernetes 服务的集群 IP，因为不支持将虚拟 IP 作为目标地址。

## 访问没有选择算符的 Service

访问没有选择算符的 Service 与有选择算符的 Service 的原理相同。在没有选择算符的 Service 示例中，流量被路由到 EndpointSlice 清单中定义的两个端点之一：通过 TCP 协议连接到 10.1.2.3 或 10.4.5.6 的 9376 端口。

## EndpointSlices

EndpointSlices 对象表示某个 Service 的后端网络端点的子集（切片）。

你的 Kubernetes 集群会跟踪每个 EndpointSlices 所表示的端点数量。如果 Service 的端点太多以至于达到阈值，Kubernetes 会添加另一个空的 EndpointSlices 并在其中存储新的端点信息。默认情况下，一旦现有 EndpointSlices 都包含至少 100 个端点，Kubernetes 就会创建一个新的 EndpointSlices。在需要添加额外的端点之前，Kubernetes 不会创建新的 EndpointSlices。

## Endpoints（已弃用）

因此，推荐所有客户端使用 EndpointSlices API 来替换 Endpoints。

## 超出容量的端点

Kubernetes 限制单个 Endpoints 对象中可以容纳的端点数量。当一个 Service 拥有 1000 个以上支撑端点时，Kubernetes 会截断 Endpoints 对象中的数据。由于一个 Service 可以链接到多个 EndpointSlices 之上，所以 1000 个支撑端点的限制仅影响旧版的 Endpoints API。

如出现端点过多的情况，Kubernetes 选择最多 1000 个可能的后端端点存储到 Endpoints 对象中，并在 Endpoints 上设置注解 endpoints.kubernetes.io/over-capacity: truncated。如果后端 Pod 的数量降至 1000 以下，控制平面也会移除该注解。

请求流量仍会被发送到后端，但任何依赖旧版 Endpoints API 的负载均衡机制最多只能将流量发送到1000 个可用的支撑端点。

这一 API 限制也意味着你不能手动将 Endpoints 更新为拥有超过 1000 个端点。

## 应用协议

appProtocol 字段提供了一种为每个 Service 端口设置应用协议的方式。此字段被实现代码用作一种提示信息，以便针对实现能够理解的协议提供更为丰富的行为。此字段的取值会被映射到对应的 Endpoints 和 EndpointSlice 对象中。

## 多端口 Service

与一般的 Kubernetes 名称一样，端口名称只能包含小写字母、数字和 -。端口名称还必须以字母或数字开头和结尾。

例如，名称 123-abc 和 web 是合法的，但是 123_abc 和 -web 不合法。

## Service 类型

对一些应用的某些部分（如前端），你可能希望将其公开于某外部 IP 地址，也就是可以从集群外部访问的某个地址。

Kubernetes Service 类型允许指定你所需要的 Service 类型。

ClusterIP: 通过集群的内部 IP 公开 Service，选择该值时 Service 只能够在集群内部访问。这也是你没有为 Service 显式指定 type 时使用的默认值。你可以使用 Ingress 或者 Gateway API 向公共互联网公开服务。

NodePort: 通过每个节点上的 IP 和静态端口（NodePort）公开 Service。为了让 Service 可通过节点端口访问，Kubernetes 会为 Service 配置集群 IP 地址，相当于你请求了 type: ClusterIP 的 Service。

LoadBalancer: 使用云平台的负载均衡器向外部公开 Service。Kubernetes 不直接提供负载均衡组件；你必须提供一个，或者将你的 Kubernetes 集群与某个云平台集成。

ExternalName: 将服务映射到 externalName 字段的内容（例如，映射到主机名 api.foo.bar.example）。该映射将集群的 DNS 服务器配置为返回具有该外部主机名值的 CNAME 记录。集群不会为之创建任何类型代理。

Service API 中的 type 字段被设计为层层递进的形式 - 每层都建立在前一层的基础上。但是，这种层层递进的形式有一个例外。你可以在定义 LoadBalancer Service 时禁止负载均衡器分配 NodePort。

## type: ClusterIP

此默认 Service 类型从你的集群中为此预留的 IP 地址池中分配一个 IP 地址。

## 选择自己的 IP 地址

在创建 Service 的请求中，你可以通过设置 spec.clusterIP 字段来指定自己的集群 IP 地址。比如，希望复用一个已存在的 DNS 条目，或者遗留系统已经配置了一个固定的 IP 且很难重新配置。

你所选择的 IP 地址必须是合法的 IPv4 或者 IPv6 地址，并且这个 IP 地址在 API 服务器上所配置的 service-cluster-ip-range CIDR 范围内。如果你尝试创建一个带有非法 clusterIP 地址值的 Service，API 服务器会返回 HTTP 状态码 422，表示值不合法。

请阅读避免冲突节，以了解 Kubernetes 如何协助降低两个不同的 Service 试图使用相同 IP 地址的风险和影响。

## type: NodePort

如果你将 type 字段设置为 NodePort，则 Kubernetes 控制平面将在--service-node-port-range 标志所指定的范围内分配端口（默认值：30000-32767）。每个节点将该端口（每个节点上的相同端口号）上的流量代理到你的 Service。你的 Service 在其 .spec.ports[*].nodePort 字段中报告已分配的端口。

使用 NodePort 可以让你自由设置自己的负载均衡解决方案，配置 Kubernetes 不完全支持的环境，甚至直接公开一个或多个节点的 IP 地址。

对于 NodePort 类型 Service，Kubernetes 额外分配一个端口（TCP、UDP 或 SCTP 以匹配 Service 的协议）。集群中的每个节点都将自己配置为监听所分配的端口，并将流量转发到与该 Service 关联的某个就绪端点。通过使用合适的协议（例如 TCP）和适当的端口（分配给该 Service）连接到任何一个节点，你就能够从集群外部访问 type: NodePort Service。

## 选择你自己的端口

如果需要特定的端口号，你可以在 nodePort 字段中指定一个值。控制平面将或者为你分配该端口，或者报告 API 事务失败。这意味着你需要自行注意可能发生的端口冲突。你还必须使用有效的端口号，该端口号在配置用于 NodePort 的范围内。

## 预留 NodePort 端口范围以避免发生冲突

为 NodePort Service 分配端口的策略既适用于自动分配的情况，也适用于手动分配的场景。当某个用于希望创建一个使用特定端口的 NodePort Service 时，该目标端口可能与另一个已经被分配的端口冲突。

为了避免这个问题，用于 NodePort Service 的端口范围被分为两段。动态端口分配默认使用较高的端口段，并且在较高的端口段耗尽时也可以使用较低的端口段。用户可以从较低端口段中分配端口，降低端口冲突的风险。

## type: NodePort Service 的 IP 地址配置

当 kube-proxy 处于 iptables 模式时，NodePort Service 默认在所有节点 IP 上可用。当处于 nftables 模式时，默认仅在节点的主 IP（或双栈主 IP）上可用。

例如，如果使用 --nodeport-addresses=192.168.0.0/24 参数启动 kube-proxy，那么 kube-proxy 会在每个节点上查找该子网内的本地 IP 地址，并仅通过该 IP 提供 NodePort Service。

## 通过本机回路访问 type: NodePort Service

那些自带服务代理实现的第三方网络插件可能支持，也可能不支持本机回路上的 NodePort Service；请参考相应插件的文档。

此 Service 的可见形式为 :spec.ports[*].nodePort 以及 .spec.clusterIP:spec.ports[*].port。如果设置了 kube-proxy 的 --nodeport-addresses 标志或 kube-proxy 配置文件中的等效字段，则 将是一个被过滤的节点 IP 地址（或可能是多个 IP 地址）。

## type: LoadBalancer

来自外部负载均衡器的流量将被直接重定向到后端各个 Pod 上，云平台决定如何进行负载平衡。

要实现 type: LoadBalancer 的服务，Kubernetes 通常首先进行与请求 type: NodePort 服务类似的更改。cloud-controller-manager 组件随后配置外部负载均衡器，以将流量转发到所分配的节点端口。

你可以将负载均衡 Service 配置为忽略分配节点端口，前提是云平台实现支持这点。

某些云平台允许你设置 loadBalancerIP。这时，平台将使用用户指定的 loadBalancerIP 来创建负载均衡器。如果没有设置 loadBalancerIP 字段，平台将会给负载均衡器分配一个临时 IP。如果设置了 loadBalancerIP，但云平台并不支持这一特性，所设置的 loadBalancerIP 值将会被忽略。

针对 Service 的 .spec.loadBalancerIP 字段已在 Kubernetes v1.24 中被弃用。

此字段的定义模糊，其含义因实现而异。它也不支持双协议栈联网。此字段可能会在未来的 API 版本中被移除。

如果你正在集成某云平台，该平台通过（特定于平台的）注解为 Service 指定负载均衡器 IP 地址，你应该切换到这种做法。

如果你正在为集成到 Kubernetes 的负载均衡器编写代码，请避免使用此字段。你可以与 Gateway 而不是 Service 集成，或者你可以在 Service 上定义自己的（特定于提供商的）注解，以指定等效的细节。

## 节点存活态对负载均衡器流量的影响

负载均衡器运行状态检查对于现代应用程序至关重要，它们用于确定负载均衡器应将流量分派到哪个服务器（虚拟机或 IP 地址）。Kubernetes API 没有定义如何为 Kubernetes 托管负载均衡器实施运行状况检查，而是由云提供商（以及集成代码的实现人员）决定其行为。负载均衡器运行状态检查广泛用于支持 Service 的 externalTrafficPolicy 字段。

## 混合协议类型的负载均衡器

默认情况下，对于 LoadBalancer 类型的 Service，当其中定义了多个端口时，所有端口必须使用相同的协议，并且该协议必须是被云平台支持的。

当 Service 中定义了多个端口时，特性门控 MixedProtocolLBService（从 kube-apiserver 1.24 版本起默认为启用）允许 LoadBalancer 类型的 Service 使用不同的协议。

可用于负载均衡 Service 的协议集合由你的云平台决定，他们可能在 Kubernetes API 强制执行的限制之外另加一些约束。

## 禁用负载均衡 Service 的节点端口分配

通过设置 Service 的 spec.allocateLoadBalancerNodePorts 为 false，你可以对 LoadBalancer 类型的 Service 禁用节点端口分配操作。这仅适用于负载均衡器的实现能够直接将流量路由到 Pod 而不是使用节点端口的情况。默认情况下，spec.allocateLoadBalancerNodePorts 为 true，LoadBalancer 类型的 Service 也会继续分配节点端口。如果某已有 Service 已被分配节点端口，如果将其属性 spec.allocateLoadBalancerNodePorts 设置为 false，这些节点端口不会被自动释放。你必须显式地在每个 Service 端口中删除 nodePorts 项以释放对应的端口。

## 设置负载均衡器实现的类别

对于 type 设置为 LoadBalancer 的 Service，spec.loadBalancerClass 字段允许你使用有别于云平台的默认负载均衡器的实现。

默认情况下，.spec.loadBalancerClass 是未设置的，如果集群使用 --cloud-provider 件标志配置了云平台，LoadBalancer 类型 Service 会使用云平台的默认负载均衡器实现。

如果你设置了 .spec.loadBalancerClass，则假定存在某个与所指定的类相匹配的负载均衡器实现在监视 Service 变更。所有默认的负载均衡器实现（例如，由云平台所提供的）都会忽略设置了此字段的 Service。.spec.loadBalancerClass 只能设置到类型为 LoadBalancer 的 Service 之上，而且一旦设置之后不可变更。

.spec.loadBalancerClass 的值必须是一个标签风格的标识符，可以有选择地带有类似 "internal-vip" 或 "example.com/internal-vip" 这类前缀。没有前缀的名字是保留给最终用户的。

## 负载均衡器 IP 地址模式

对于 type: LoadBalancer 的 Service，控制器可以设置 .status.loadBalancer.ingress.ipMode。.status.loadBalancer.ingress.ipMode 指定负载均衡器 IP 的行为方式。此字段只能在 .status.loadBalancer.ingress.ip 字段也被指定时才能指定。

## 内部负载均衡器

在混合环境中，有时有必要在同一（虚拟）网络地址段内路由来自 Service 的流量。

在水平分割（Split-Horizon）DNS 环境中，你需要两个 Service 才能将内部和外部流量都路由到你的端点。

## type: ExternalName

类型为 ExternalName 的 Service 将 Service 映射到 DNS 名称，而不是典型的选择算符，例如 my-service 或者 cassandra。你可以使用 spec.externalName 参数指定这些 Service。

type: ExternalName 的 Service 接受 IPv4 地址字符串，但将该字符串视为由数字组成的 DNS 名称，而不是 IP 地址（然而，互联网不允许在 DNS 中使用此类名称）。类似于 IPv4 地址的外部名称无法被 DNS 服务器解析。

如果你想要将 Service 直接映射到某特定 IP 地址，请考虑使用无头服务。

当查找主机 my-service.prod.svc.cluster.local 时，集群 DNS 服务返回 CNAME 记录，其值为 my.database.example.com。访问 my-service 的方式与访问其他 Service 的方式相同，主要区别在于重定向发生在 DNS 级别，而不是通过代理或转发来完成。如果后来你决定将数据库移到集群中，则可以启动其 Pod，添加适当的选择算符或端点并更改 Service 的 type。

针对 ExternalName Service 使用一些常见的协议，包括 HTTP 和 HTTPS，可能会有问题。如果你使用 ExternalName Service，那么集群内客户端使用的主机名与 ExternalName 引用的名称不同。

对于使用主机名的协议，这一差异可能会导致错误或意外响应。HTTP 请求将具有源服务器无法识别的 Host: 标头；TLS 服务器将无法提供与客户端连接的主机名匹配的证书。

## 无头服务（Headless Services）

有时你并不需要负载均衡，也不需要单独的 Service IP。遇到这种情况，可以通过显式设置集群 IP（spec.clusterIP）的值为 "None" 来创建无头服务（Headless Service）。

你可以使用无头 Service 与其他服务发现机制交互，而不必绑定到 Kubernetes 的实现。

无头 Service 不会获得集群 IP，kube-proxy 不会处理这类 Service，而且平台也不会为它们提供负载均衡或路由支持。

无头 Service 允许客户端直接连接到它所偏好的任一 Pod。无头 Service 不使用虚拟 IP 地址和代理配置路由和数据包转发；相反，无头 Service 通过内部 DNS 记录报告各个 Pod 的端点 IP 地址，这些 DNS 记录是由集群的 DNS 服务所提供的。这些 DNS 记录是由集群内部 DNS 服务所提供的要定义无头 Service，你需要将 .spec.type 设置为 ClusterIP（这也是 type 的默认值），并进一步将 .spec.clusterIP 设置为 None。

字符串值 None 是一种特殊情况，与未设置 .spec.clusterIP 字段不同。

## 带选择算符的 Service

对定义了选择算符的无头 Service，Kubernetes 控制平面在 Kubernetes API 中创建 EndpointSlices 对象，并且修改 DNS 配置返回 A 或 AAAA 记录（IPv4 或 IPv6 地址），这些记录直接指向 Service 的后端 Pod 集合。

## 无选择算符的 Service

当你定义无选择算符的无头 Service 时，port 必须与 targetPort 匹配。

## 服务发现

对于在集群内运行的客户端，Kubernetes 支持两种主要的服务发现模式：环境变量和 DNS。

## 环境变量

当 Pod 运行在某 Node 上时，kubelet 会在其中为每个活跃的 Service 添加一组环境变量。kubelet 会添加环境变量 {SVCNAME}_SERVICE_HOST 和 {SVCNAME}_SERVICE_PORT。这里 Service 的名称被转为大写字母，横线被转换成下划线。

当你的 Pod 需要访问某 Service，并且你在使用环境变量方法将端口和集群 IP 发布到客户端 Pod 时，必须在客户端 Pod 出现之前创建该 Service。否则，这些客户端 Pod 中将不会出现对应的环境变量。

如果仅使用 DNS 来发现 Service 的集群 IP，则无需担心此顺序问题。

Kubernetes 还支持并提供与 Docker Engine 的"legacy container links"兼容的变量。你可以阅读 makeLinkVariables 来了解这是如何在 Kubernetes 中实现的。

## DNS

你可以（并且几乎总是应该）使用插件（add-on）来为 Kubernetes 集群安装 DNS 服务。

能够感知集群的 DNS 服务器（例如 CoreDNS）会监视 Kubernetes API 中的新 Service，并为每个 Service 创建一组 DNS 记录。如果在整个集群中都启用了 DNS，则所有 Pod 都应该能够通过 DNS 名称自动解析 Service。

例如，如果你在 Kubernetes 命名空间 my-ns 中有一个名为 my-service 的 Service，则控制平面和 DNS 服务共同为 my-service.my-ns 生成 DNS 记录。名字空间 my-ns 中的 Pod 应该能够通过按名检索 my-service 来找到 Service（my-service.my-ns 也可以）。

其他名字空间中的 Pod 必须将名称限定为 my-service.my-ns。这些名称将解析为分配给 Service 的集群 IP。

Kubernetes 还支持命名端口的 DNS SRV（Service）记录。如果 Service my-service.my-ns 具有名为 http　的端口，且协议设置为 TCP，则可以用 _http._tcp.my-service.my-ns 执行 DNS SRV 查询以发现 http 的端口号以及 IP 地址。

Kubernetes DNS 服务器是唯一的一种能够访问 ExternalName 类型的 Service 的方式。关于 ExternalName 解析的更多信息可以查看 Service 与 Pod 的 DNS。

## 虚拟 IP 寻址机制

阅读虚拟 IP 和 Service 代理以了解 Kubernetes 提供的使用虚拟 IP 地址公开 Service 的机制。

## 流量策略

你可以设置 .spec.internalTrafficPolicy 和 .spec.externalTrafficPolicy 字段来控制 Kubernetes 如何将流量路由到健康（“就绪”）的后端。

## 流量分发控制

PreferSameZone: 表示优先将流量路由到与客户端处于同一区域中的端点。

PreferSameNode: 表示优先将流量路由到与客户端处于同一节点上的端点。

PreferClose（已弃用）: 这是 PreferSameZone 的一个较旧的别名，其语义不太明确。

## 会话的黏性

如果你想确保来自特定客户端的连接每次都传递到同一个 Pod，你可以配置基于客户端 IP 地址的会话亲和性。可阅读会话亲和性来进一步学习。

## 外部 IP

所有用户都应开始逐步淘汰 externalIPs。请考虑改用外部负载均衡控制器或网关 API 实现。

如果有外部 IP 能够路由到一个或多个集群节点上，则 Kubernetes Service 可以在这些 externalIPs 上公开出去。当网络流量进入集群时，如果外部 IP（作为目的 IP 地址）和端口都与该 Service 匹配，Kubernetes 所配置的规则和路由会确保流量被路由到该 Service 的端点之一。

Kubernetes 不负责管理 externalIPs 的分配，这一工作是集群管理员的职责。

## API 对象

Service 是 Kubernetes REST API 中的顶级资源。你可以找到有关 Service 对象 API 的更多详细信息。
