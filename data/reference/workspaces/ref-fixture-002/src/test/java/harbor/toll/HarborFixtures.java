package harbor.toll;

import harbor.toll.domain.BoothId;
import harbor.toll.usecase.CollectToll;
import harbor.toll.usecase.CollectNightToll;
import org.vernac.runtime.tenancy.TenantId;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

@Configuration(proxyBeanMethods = false)
@Import({CollectToll.class, CollectNightToll.class})
public class HarborFixtures {
    @Bean
    TenantId tenantId() {
        return TenantId.of(UUID.fromString("00000000-0000-4000-8000-000000000003"));
    }

    @Bean
    BoothId mainBooth() {
        return BoothId.of("00000000-0000-4000-8000-000000000001");
    }

    @Bean
    BoothId expressBooth() {
        return BoothId.of("00000000-0000-4000-8000-000000000002");
    }
}
