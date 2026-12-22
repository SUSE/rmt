$LOAD_PATH.push File.expand_path(__dir__, '..')

require 'scc_suma_api/engine'

module SccSumaApi
  class EntitledProducts
    # matches the server and proxy products of the Manager family, including the
    # Multi-Linux-Manager-* identifiers 5.x ships under. Only ever used together
    # with a version pin: on its own this also matches Manager Server 4.2, 4.3
    # and Proxy 4.3, which an MLM 5.2 server cannot install and has no use for
    MANAGER_IDENTIFIER_PATTERN = '%manager%'.freeze

    # client tools are keyed to the managed client's OS, not to the MLM version,
    # so they are matched separately and are deliberately not version pinned: a
    # tools channel for SLE is version 12, 15 or 16 and one for Ubuntu is 2204,
    # so pinning them to 5.2 would drop every one of them
    #
    # 5.x renamed the whole family. Multi-Linux-ManagerTools-{SLE,SL-Micro,
    # SLE-Micro,Debian,Ubuntu,EL} is the complete set an MLM 5.x server
    # redistributes, EL being SUSE Liberty Linux 7 to 10 and its RHEL clones
    #
    # notice: 'managertools' is one word, so neither 'manager-tools' nor 'client-tools' matches it
    MLM5_CLIENT_TOOLS_PATTERN = 'multi-linux-managertools-%'.freeze

    # the 4.x generation of the same channels, under the names they shipped
    # under before the rename. A 5.x server has no use for these and a 4.x
    # server cannot use the new ones, so the two sets are never mixed
    LEGACY_CLIENT_TOOLS_PATTERNS = %w[
      sle-manager-tools%
      sle-clienttools%
      el-managertools%
      res-managertools%
      res-manager-client%
      debian-manager-client%
      ubuntu-manager-client%
    ].freeze

    # beta channels exist for most of the above. They are a separate entitlement
    # and are never part of what a server redistributes by default
    BETA_IDENTIFIER_PATTERN = '%beta%'.freeze

    MANAGER_INSTANCE_IDENTIFIER = 'suse-manager-server'.freeze

    def initialize(system, headers)
      @system = system
      @headers = headers
    end

    # what the auth layer permits: every version of an activated identifier, so
    # a customer browsing SUMA can see what else they are entitled to run.
    def products
      @products ||= (related_products + free_sles_modules + manager_products).uniq
    end

    # what the MLM endpoint advertises: the activated products at the activated
    # version only, plus the Manager channels the server redistributes. An MLM
    # 5.2 server is offered SLES 15 SP7 and the Manager repos, not SP1 to SP6
    def advertised_products
      @advertised_products ||= (activated_products + free_sles_modules + manager_products).uniq
    end

    def product_ids
      products.map(&:id)
    end

    def advertised_product_ids
      advertised_products.map(&:id)
    end

    def repository_paths
      products.flat_map { |product| product.repositories.pluck(:local_path) }
    end

    private

    attr_reader :system, :headers

    # every version of what the system has activated. An ordinary system is held
    # to its own arch because it can only ever install its own; an MLM server is
    # not, because it mirrors content for managed clients of every arch
    def related_products
      pairs = system.products.pluck(:identifier, :arch).uniq
      return [] if pairs.empty?
      return Product.where(identifier: pairs.map(&:first).uniq).to_a if manager_system?

      pairs
        .map { |identifier, arch| Product.where(identifier: identifier, arch: arch) }
        .reduce { |all, scope| all.or(scope) }
        .to_a
    end

    # the activations themselves, pinned to the activated version. For an MLM
    # server this widens across arches for the same reason related_products
    # does: its managed clients are not all x86_64
    def activated_products
      return system.products.to_a unless manager_system?

      pairs = system.products.pluck(:identifier, :version).uniq
      return [] if pairs.empty?

      pairs
        .map { |identifier, version| Product.where(identifier: identifier, version: version) }
        .reduce { |all, scope| all.or(scope) }
        .to_a
    end

    # SLE Micro is entitled to the free SLES modules of its own arch. SAP modules
    # are not part of that free entitlement
    def free_sles_modules
      return [] unless micro_system?

      arch = system.products.pluck(:arch).first
      return [] if arch.blank?

      Product
        .where("lower(identifier) LIKE 'sle-module%' OR lower(identifier) = 'packagehub'")
        .where.not("lower(identifier) LIKE '%sap%'")
        .where(arch: arch, free: true)
        .to_a
    end

    # an MLM server redistributes the proxy and client tools channels to the
    # systems it manages, so those are part of its own entitlement
    def manager_products
      return [] unless manager_system?

      (manager_family_products + client_tools_products).uniq
    end

    # the proxy and server channels, pinned to the version the caller is itself
    # running. Without the pin an MLM 5.2 server is offered Manager Server 4.2,
    # 4.3 and Proxy 4.3, every one of which answers 403 when it tries them
    def manager_family_products
      return [] if manager_version.blank?

      Product
        .where('identifier LIKE ?', MANAGER_IDENTIFIER_PATTERN)
        .where(version: manager_version)
        .to_a
    end

    # the tools channels for every client OS this server can manage, of the
    # generation that matches the server itself
    def client_tools_products
      patterns = manager_major_version >= 5 ? [MLM5_CLIENT_TOOLS_PATTERN] : LEGACY_CLIENT_TOOLS_PATTERNS

      patterns
        .map { |pattern| Product.where('lower(identifier) LIKE ?', pattern) }
        .reduce { |all, scope| all.or(scope) }
        .where.not('lower(identifier) LIKE ?', BETA_IDENTIFIER_PATTERN)
        .to_a
    end

    def manager_major_version
      manager_version.to_s.split('.').first.to_i
    end

    # the MLM version the caller is running, from its own activation. The
    # instance header is the fallback for MLM on Micro, where the Manager
    # product is not activated and the headers are all there is to go on
    def manager_version
      return @manager_version if defined?(@manager_version)

      activated = system.products.find { |product| product.identifier.downcase.include?('manager') }
      @manager_version = activated&.version.presence || headers['X-Instance-Version'].presence
    end

    def micro_system?
      system.products.any? { |product| product.identifier.downcase.include?('micro') }
    end

    def manager_system?
      return @manager_system if defined?(@manager_system)

      @manager_system = system.products.any? do |product|
        identifier = product.identifier.downcase
        # MLM 5.x on Micro reaches the Manager channels through its instance
        # headers, MLM on SLES is recognised by its own product
        identifier.include?('manager-server') || (identifier.include?('micro') && manager_instance_headers?)
      end
    end

    def manager_instance_headers?
      headers.fetch('X-Instance-Identifier', '').casecmp(MANAGER_INSTANCE_IDENTIFIER).zero? &&
        headers.fetch('X-Instance-Version', '0').split('.')[0].to_i >= 5
    end
  end
end
