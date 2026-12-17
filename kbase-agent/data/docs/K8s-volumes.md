# Kubernetes · 卷

数据共享可以发生在容器内不同本地进程之间，或在不同容器之间，或在多个 Pod 之间。

## 为什么卷很重要

在你学习卷、持久卷（PersistentVolume）和持久卷申领（PersistentVolumeClaim）之前，你应该先了解 Pod，确保你理解 Kubernetes 如何使用 Pod 来运行容器。

## 卷是如何工作的

Kubernetes 支持很多类型的卷。Pod 可以同时使用任意数目的卷类型。临时卷类型将生命期关联到特定的 Pod，但持久卷可以比任意独立 Pod 的生命期长。当 Pod 不再存在时，Kubernetes 也会销毁临时卷；不过 Kubernetes 不会销毁持久卷。对于给定 Pod 中任何类型的卷，在容器重启期间数据都不会丢失。

卷的核心是一个目录，其中可能存有数据，Pod 中的容器可以访问该目录中的数据。所采用的特定的卷类型将决定该目录如何形成的、使用何种介质保存数据以及目录中存放的内容。

使用卷时, 在 .spec.volumes 字段中设置为 Pod 提供的卷，并在.spec.containers[*].volumeMounts 字段中声明卷在容器中的挂载位置。

当 Pod 被启动时，容器中的进程看到的文件系统视图是由它们的容器镜像的初始内容以及挂载在容器中的卷（如果定义了的话）所组成的。其中根文件系统同容器镜像的内容相吻合。任何在该文件系统下的写入操作，如果被允许的话，都会影响接下来容器中进程访问文件系统时所看到的内容。卷被挂载在镜像中的指定路径下。Pod 配置中的每个容器必须独立指定各个卷的挂载位置。

卷不能挂载到其他卷之上（不过存在一种使用 subPath 的相关机制），也不能与其他卷有硬链接。

## configMap

configMap 卷提供了向 Pod 注入配置数据的方法。ConfigMap 对象中存储的数据可以被 configMap 类型的卷引用，然后被 Pod 中运行的容器化应用使用。

log-config ConfigMap 以卷的形式挂载，并且存储在 log_level 条目中的所有内容都被挂载到 Pod 的 /etc/config/log_level.conf 路径下。请注意，这个路径来源于卷的 mountPath 和 log_level 键对应的 path。

## downwardAPI

downwardAPI 卷用于为应用提供 downward API 数据。在这类卷中，所公开的数据以纯文本格式的只读文件形式存在。

容器以 subPath 卷挂载方式使用 downward API 时，在字段值更改时将不能接收到它的更新。

## emptyDir

对于定义了 emptyDir 卷的 Pod，在 Pod 被指派到某节点时此卷会被创建。就像其名称所表示的那样，emptyDir 卷最初是空的。尽管 Pod 中的容器挂载 emptyDir 卷的路径可能相同也可能不同，但这些容器都可以读写 emptyDir 卷中相同的文件。当 Pod 因为某些原因被从节点上删除时，emptyDir 卷中的数据也会被永久删除。

容器崩溃并不会导致 Pod 被从节点上移除，因此容器崩溃期间 emptyDir 卷中的数据是安全的。

emptyDir.medium 字段用来控制 emptyDir 卷的存储位置。默认情况下，emptyDir 卷存储在该节点所使用的介质上；此处的介质可以是磁盘、SSD 或网络存储，这取决于你的环境。你可以将 emptyDir.medium 字段设置为 "Memory"，以告诉 Kubernetes 为你挂载 tmpfs（基于 RAM 的文件系统）。虽然 tmpfs 速度非常快，但是要注意它与磁盘不同，并且你所写入的所有文件都会计入容器的内存消耗，受容器内存限制约束。

你可以通过为默认介质指定大小限制，来限制 emptyDir 卷的存储容量。此存储是从节点临时存储中分配的。如果来自其他来源（如日志文件或镜像分层数据）的数据占满了存储，emptyDir 可能会在达到此限制之前发生存储容量不足的问题。

使用内存作为介质的 emptyDir 卷时，请查阅此处，了解有关资源管理方面的注意事项。

emptyDir.mode 字段用于设置 emptyDir 目录的 Unix 权限位，取值范围为 0000 到 01777（八进制）。与 Secret 和 ConfigMap 卷上的 defaultMode 字段用法一致。如果未指定 mode，则目录将以默认的 0777 权限创建。

设置自定义模式适用于以下场景：仅允许属主和属组访问（例如 0750），或在共享目录上设置粘滞位，使得只有文件属主才能删除自己的文件（例如 01777）。

如果在 Pod 的安全上下文中设置了 fsGroup，则 fsGroup 所应用的组权限会覆盖此处指定的 mode。mode 字段在 Windows 上无效。

## fc（光纤通道）

fc 卷类型允许将现有的光纤通道块存储卷挂载到 Pod 中。可以使用卷配置中的参数 targetWWNs 来指定单个或多个目标 WWN（World Wide Names）。如果指定了多个 WWN，targetWWNs 期望这些 WWN 来自多路径连接。

你必须配置 FC SAN Zoning，以便预先向目标 WWN 分配和屏蔽这些 LUN（卷），这样 Kubernetes 主机才可以访问它们。

## gcePersistentDisk（已弃用）

在 Kubernetes 中，所有针对树内 gcePersistentDisk 类型的操作都会被重定向到 pd.csi.storage.gke.io CSI 驱动。

gcePersistentDisk 源代码树内卷存储驱动在 Kubernetes v1.17 版本中被弃用，在 v1.28 版本中被完全移除。

Kubernetes 项目建议你转为使用 Google Compute Engine Persistent Disk CSI 第三方存储驱动插件。

## gitRepo（已禁用）

Kubernetes 不包含 gitRepo 卷驱动。提供使用此驱动方法的最后一个版本是 Kubernetes v1.35，并且自从 v1.11 小版本发布以来，它已被弃用。

如果需要制备已挂载 Git 仓库的 Pod，你可以将 EmptyDir 卷挂载到 Init 容器中，使用 Git 命令完成仓库的克隆操作，然后将 EmptyDir 卷挂载到 Pod 的容器中。

## hostPath

hostPath 卷能将主机节点文件系统上的文件或目录挂载到你的 Pod 中。虽然这不是大多数 Pod 需要的，但是它为一些应用提供了强大的逃生舱。

使用 hostPath 类型的卷存在许多安全风险。如果可以，你应该尽量避免使用 hostPath 卷。例如，你可以改为定义并使用 local PersistentVolume。

如果你通过准入时的验证来限制对节点上特定目录的访问，这种限制只有在你额外要求所有 hostPath 卷的挂载都是只读的情况下才有效。如果你允许不受信任的 Pod 以读写方式挂载任意主机路径，则该 Pod 中的容器可能会破坏可读写主机挂载卷的安全性。

## hostPath 卷类型

除了必需的 path 属性外，你还可以选择为 hostPath 卷指定 type。

FileOrCreate 模式不会创建文件的父目录。如果挂载文件的父目录不存在，Pod 将启动失败。为了确保这种模式正常工作，你可以尝试分别挂载目录和文件，如 hostPath 的 FileOrCreate 示例所示。

下层主机上创建的某些文件或目录只能由 root 用户访问。此时，你需要在特权容器中以 root 身份运行进程，或者修改主机上的文件权限，以便能够从 hostPath 卷读取数据（或将数据写入到 hostPath 卷）。

## hostPath FileOrCreate 配置示例

以下清单定义了一个 Pod，将 /var/local/aaa 挂载到 Pod 中的单个容器内。如果节点上还没有路径 /var/local/aaa，kubelet 会创建这一目录，然后将其挂载到 Pod 中。

如果 /var/local/aaa 已经存在但不是一个目录，Pod 会失败。此外，kubelet 还会尝试在该目录内创建一个名为 /var/local/aaa/1.txt 的文件（从主机的视角来看）；如果在该路径上已经存在某个东西且不是常规文件，则 Pod 会失败。

## image

image 卷源代表一个在 kubelet 主机上可用的 OCI 对象（容器镜像或工件）。

Always: kubelet 始终尝试拉取此引用。如果拉取失败，kubelet 会将 Pod 设置为 Failed。

Never: kubelet 从不拉取此引用，仅使用本地镜像或工件。如果本地没有任何镜像层存在，或者该镜像的清单未被缓存，则 Pod 会变为 Failed。

IfNotPresent: 如果引用在磁盘上不存在，kubelet 会进行拉取。如果引用不存在且拉取失败，则 Pod 会变为 Failed。

如果 Pod 被删除并重新创建，此卷会被重新解析，这意味着在 Pod 重新创建时将可以访问新的远程内容。在 Pod 启动期间解析或拉取镜像失败将导致容器无法启动，并可能显著增加延迟。如果失败，将使用正常的卷回退进行重试，并输出 Pod 失败的原因和相关消息。

此卷可以挂载的对象类型由主机上的容器运行时实现负责定义，至少必须包含容器镜像字段所支持的所有有效类型。OCI 对象将以只读方式被挂载到单个目录（spec.containers[*].volumeMounts[*].mountPath）中。

pullPolicy: 拉取 OCI 对象的策略。可能的值为：Always、Never 或 IfNotPresent。如果指定了 :latest 标记，则默认为 Always，否则默认为 IfNotPresent。

## Pod 状态与 image 卷

如果在你的集群中启用了 ImageVolumeWithDigest 特性门控，那么每当你为 Pod 指定一个 image 卷时，kubelet 都会更新 Pod 状态，记录作为卷来源使用的容器镜像的摘要（digest）。

下面是一个正在运行的 Pod 的简化示例，以 YAML 表示，其中已包含状态更新。请注意容器状态中 volumeMounts 下新增的 ImageRef 字段。

## iscsi

iscsi 卷能将 iSCSI（基于 IP 的 SCSI）卷挂载到你的 Pod 中。不像 emptyDir 那样会在删除 Pod 的同时也会被删除，iscsi 卷的内容在删除 Pod 时会被保留，卷只是被卸载。这意味着 iscsi 卷可以被预先填充数据，并且这些数据可以在 Pod 之间共享。

在使用 iSCSI 卷之前，你必须拥有自己的 iSCSI 服务器，并在上面创建卷。

iSCSI 的一个特点是它可以同时被多个用户以只读方式挂载。这意味着你可以用数据集预先填充卷，然后根据需要在尽可能多的 Pod 上使用它。不幸的是，iSCSI 卷只能由单个使用者以读写模式挂载。不允许同时写入。

## local

与 hostPath 卷相比，local 卷能够以持久和可移植的方式使用，而无需手动将 Pod 调度到节点。系统通过查看 PersistentVolume 的节点亲和性配置，就能了解卷的节点约束。

然而，local 卷仍然取决于底层节点的可用性，并不适合所有应用程序。如果节点变得不健康，那么 local 卷也将变得不可被 Pod 访问。使用它的 Pod 将不能运行。使用 local 卷的应用程序必须能够容忍这种可用性的降低，以及因底层磁盘的耐用性特征而带来的潜在的数据丢失风险。

使用 local 卷时，你需要设置 PersistentVolume 对象的 nodeAffinity 字段。Kubernetes 调度器使用 PersistentVolume 的 nodeAffinity 信息来将使用 local 卷的 Pod 调度到正确的节点。

PersistentVolume 对象的 volumeMode 字段可被设置为 "Block"（而不是默认值 "Filesystem"），以将 local 卷作为原始块设备暴露出来。

使用 local 卷时，建议创建一个 StorageClass 并将其 volumeBindingMode 设置为 WaitForFirstConsumer。要了解更多详细信息，请参考 local StorageClass 示例。延迟卷绑定的操作可以确保 Kubernetes 在为 PersistentVolumeClaim 作出绑定决策时，会评估 Pod 可能具有的其他节点约束，例如：如节点资源需求、节点选择器、Pod 亲和性和 Pod 反亲和性。

你可以在 Kubernetes 之外单独运行静态驱动以改进对 local 卷的生命周期管理。请注意，此驱动尚不支持动态配置。有关如何运行外部 local 卷驱动，请参考 local 卷驱动用户指南。

如果不使用外部静态驱动来管理卷的生命周期，用户需要手动清理和删除 local 类型的持久卷。

## nfs

nfs 卷能将 NFS（网络文件系统）挂载到你的 Pod 中。不像 emptyDir 那样会在删除 Pod 的同时也会被删除，nfs 卷的内容在删除 Pod 时会被保存，卷只是被卸载。这意味着 nfs 卷可以被预先填充数据，并且这些数据可以在 Pod 之间共享。

在使用 NFS 卷之前，你必须运行自己的 NFS 服务器并将目标 share 导出备用。

还需要注意，不能在 Pod 规约中指定 NFS 挂载可选项。可以选择设置服务端的挂载可选项，或者使用/etc/nfsmount.conf。此外，还可以通过允许设置挂载可选项的持久卷挂载 NFS 卷。

## persistentVolumeClaim

persistentVolumeClaim 卷用来将持久卷（PersistentVolume）挂载到 Pod 中。持久卷申领（PersistentVolumeClaim）是用户在不知道特定云环境细节的情况下“申领”持久存储（例如 iSCSI 卷）的一种方法。

## portworxVolume（已弃用）

portworxVolume 是一个可伸缩的块存储层，能够以超融合（hyperconverged）的方式与 Kubernetes 一起运行。Portworx 支持对服务器上存储的指纹处理、基于存储能力进行分层以及跨多个服务器整合存储容量。Portworx 可以以 in-guest 方式在虚拟机中运行，也可以在裸金属 Linux 节点上运行。

在 Pod 中使用 portworxVolume 之前，你要确保有一个名为 pxvol 的 PortworxVolume 存在。

## Portworx CSI 迁移

在 Kubernetes 中，默认情况下，所有针对树内 Portworx 卷的操作都会被重定向到 pxd.portworx.com 容器存储接口（CSI）驱动。Portworx CSI 驱动程序必须安装在集群上。

## secret

secret 卷用来给 Pod 传递敏感信息，例如密码。你可以将 Secret 存储在 Kubernetes API 服务器上，然后以文件的形式挂载到 Pod 中，无需直接与 Kubernetes 耦合。secret 卷由 tmpfs（基于 RAM 的文件系统）提供存储，因此它们永远不会被写入非易失性（持久化的）存储器。

## 使用 subPath

有时，在单个 Pod 中共享卷以供多方使用是很有用的。volumeMounts[*].subPath 属性可用于指定所引用的卷内的子路径，而不是其根路径。

## 使用带有扩展环境变量的 subPath

使用 subPathExpr 字段可以基于 downward API 环境变量来构造 subPath 目录名。subPath 和 subPathExpr 属性是互斥的。

在这个示例中，Pod 使用 subPathExpr 来 hostPath 卷 /var/log/pods 中创建目录 pod1。hostPath 卷采用来自 downwardAPI 的 Pod 名称生成目录名。宿主机目录 /var/log/pods/pod1 被挂载到容器的 /logs 中。

## 资源

emptyDir 卷的存储介质（例如磁盘、SSD 等）是由保存 kubelet 数据的根目录（通常是 /var/lib/kubelet）的文件系统的介质确定。Kubernetes 对 emptyDir 卷或者 hostPath 卷可以消耗的空间没有限制，容器之间或 Pod 之间也没有隔离。

## 树外（Out-of-Tree）卷插件

Out-of-Tree 卷插件包括容器存储接口（CSI）和 FlexVolume（已弃用）。它们使存储供应商能够创建自定义存储插件，而无需将插件源码添加到 Kubernetes 代码仓库。

以前，所有卷插件（如上面列出的卷类型）都是“树内（In-Tree）”的。“树内”插件是与 Kubernetes 的核心组件一同构建、链接、编译和交付的。这意味着向 Kubernetes 添加新的存储系统（卷插件）需要将代码合并到 Kubernetes 核心代码库中。

CSI 和 FlexVolume 都允许独立于 Kubernetes 代码库开发卷插件，并作为扩展部署（安装）在 Kubernetes 集群上。

对于希望创建树外（Out-Of-Tree）卷插件的存储供应商，请参考卷插件常见问题。

## CSI

容器存储接口（CSI）为容器编排系统（如 Kubernetes）定义标准接口，以将任意存储系统暴露给它们的容器工作负载。

Kubernetes v1.13 废弃了对 CSI 规范版本 0.2 和 0.3 的支持，并将在以后的版本中删除。

CSI 驱动可能并非兼容所有的 Kubernetes 版本。请查看特定 CSI 驱动的文档，以了解各个 Kubernetes 版本所支持的部署步骤以及兼容性列表。

一旦在 Kubernetes 集群上部署了 CSI 兼容卷驱动程序，用户就可以使用 csi 卷类型来挂接、挂载 CSI 驱动所提供的卷。

为每个 kube-apiserver 和每个节点上的 kubelet 启用名为 CSINodeExpandSecret 的特性门控。自 Kubernetes 1.27 版本起，此特性已默认启用，无需显式启用特性门控。在节点初始化的存储大小调整操作期间，你还必须使用支持或需要 Secret 数据的 CSI 驱动。

## CSI 原始块卷支持

具有外部 CSI 驱动程序的供应商能够在 Kubernetes 工作负载中实现原始块卷支持。

你可以和以前一样，安装自己的带有原始块卷支持的 PV/PVC，采用 CSI 对此过程没有影响。

## CSI 临时卷

有关如何开发 CSI 驱动的更多信息，请参考 kubernetes-csi 文档。

## Windows CSI 代理

CSI 节点插件需要执行多种特权操作，例如扫描磁盘设备和挂载文件系统等。这些操作在每个宿主机操作系统上都是不同的。对于 Linux 工作节点而言，容器化的 CSI 节点插件通常部署为特权容器。对于 Windows 工作节点而言，容器化 CSI 节点插件的特权操作是通过 csi-proxy 来支持的。csi-proxy 是一个由社区管理的、独立的可执行二进制文件，需要被预安装到每个 Windows 节点上。

## 从树内插件迁移到 CSI 驱动程序

CSIMigration 特性针对现有树内插件的操作会被定向到相应的 CSI 插件（应已安装和配置）。因此，操作员在过渡到取代树内插件的 CSI 驱动时，无需对现有存储类、PV 或 PVC（指树内插件）进行任何配置更改。

作为迁移的一部分，你或其他集群管理员必须安装和配置适用于该存储的 CSI 驱动。Kubernetes 不会为你安装该软件。

在完成迁移之后，你也可以定义新的 PVC 和 PV，引用原来的、内置的集成存储。只要你安装并配置了适当的 CSI 驱动，即使是全新的卷，PV 的创建仍然可以继续工作。实际的存储管理现在通过 CSI 驱动来进行。

所支持的操作和特性包括：配备（Provisioning）/删除、挂接（Attach）/解挂（Detach）、挂载（Mount）/卸载（Unmount）和调整卷大小。

## flexVolume（已弃用）

FlexVolume 是一个使用基于 exec 的模型来与驱动程序对接的树外插件接口。用户必须在每个节点上的预定义卷插件路径中安装 FlexVolume 驱动程序可执行文件，在某些情况下，控制平面节点中也要安装。

Pod 通过 flexvolume 树内插件与 FlexVolume 驱动程序交互。

FlexVolume 已被弃用。推荐使用树外 CSI 驱动来将外部存储整合进 Kubernetes。

FlexVolume 驱动的维护者应开发一个 CSI 驱动并帮助用户从 FlexVolume 驱动迁移到 CSI。FlexVolume 用户应迁移工作负载以使用对等的 CSI 驱动。

## 挂载卷的传播

挂载卷的传播是一项底层功能，不能在所有类型的卷中以一致的方式工作。建议只在 hostPath 或基于内存的 emptyDir 卷中使用。详情请参考讨论。

挂载卷的传播能力允许将容器安装的卷共享到同一 Pod 中的其他容器，甚至共享到同一节点上的其他 Pod。

然而，当 rprivate 传播选项不适用时，CRI 运行时可以转为选择 rslave 挂载传播选项（即 HostToContainer）。当挂载源包含 Docker 守护进程的根目录（/var/lib/docker）时，cri-dockerd（Docker）已知可以选择 rslave 挂载传播选项。

类似的，配置了 Bidirectional 挂载传播选项的 Pod 如果在同一卷上挂载了内容，挂载传播设置为 HostToContainer 的容器都将能看到这一变化。

该模式的典型用例是带有 FlexVolume 或 CSI 驱动的 Pod，或者需要通过 hostPath 卷在主机上挂载某些东西的 Pod。

Bidirectional 形式的挂载传播可能比较危险。它可以破坏主机操作系统，因此它只被允许在特权容器中使用。强烈建议你熟悉 Linux 内核行为。此外，由 Pod 中的容器创建的任何卷挂载必须在终止时由容器销毁（卸载）。

## 只读挂载

通过将 .spec.containers[*].volumeMounts[*].readOnly 字段设置为 true 可以使挂载只读。这不会使卷本身只读，但该容器将无法写入此卷。Pod 中的其他容器可以以读写方式挂载同一个卷。

在 Linux 上，只读挂载默认不会以递归方式只读。假如有一个 Pod 将主机的 /mnt 挂载为 hostPath 卷。如果在 /mnt/ 上有另一个以读写方式挂载的文件系统（如 tmpfs、NFS 或 USB 存储），即使挂载本身被指定为只读，挂载到容器中的卷 /mnt/ 也是可写的。

## 递归只读挂载

通过为 kubelet 和 kube-apiserver 设置 RecursiveReadOnlyMounts 特性门控，并为 Pod 设置 .spec.containers[*].volumeMounts[*].recursiveReadOnly 字段，递归只读挂载可以被启用。

当此属性被 kubelet 和 kube-apiserver 识别到时，.status.containerStatuses[*].volumeMounts[*].recursiveReadOnly 字段将被设置为 Enabled 或 Disabled。

## 属组（GID）

卷文件的属组（GID）由 Pod 的 spec.securityContext.fsGroup 控制。

## 属主（UID）

启用 AtomicWriteVolumeUserFields 特性门控后，将为 configMap、secret、downwardAPI 和 projected 卷启用文件属主（UID）字段。

在卷级别指定 defaultUser 时，会在创建时设置该卷所有数据文件的属主 UID。在项级别，user 字段控制单个文件的属主 UID，且优先于 defaultUser。

## 绑定挂载选项

这些选项按容器分别生效，因此同一 Pod 中的不同容器可以以不同的 bind 挂载选项挂载同一卷。该字段不支持用于镜像卷。

容器运行时（如 containerd 或 CRI-O）必须支持 CRI Mount 消息中的 mount_options 字段。如果运行时未声明支持此字段，kubelet 会拒绝使用 bindMountOptions 的 Pod。该字段在 Windows 节点上无效。
