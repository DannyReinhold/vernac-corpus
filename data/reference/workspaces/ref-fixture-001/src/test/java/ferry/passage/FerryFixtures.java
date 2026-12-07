package ferry.passage;

import ferry.passage.domain.CrossingId;
import ferry.passage.usecase.BookNightCrossing;
import ferry.passage.usecase.BookDayCrossing;
import ferry.passage.usecase.BookStormSeasonCrossing;
import org.vernac.runtime.tenancy.TenantId;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

@Configuration(proxyBeanMethods = false)
@Import({BookNightCrossing.class, BookDayCrossing.class, BookStormSeasonCrossing.class})
public class FerryFixtures {
    @Bean
    TenantId tenantId() {
        return TenantId.of(UUID.fromString("00000000-0000-4000-8000-000000000003"));
    }

    @Bean
    CrossingId maidenVoyage() {
        return CrossingId.of("00000000-0000-4000-8000-000000000001");
    }

    @Bean
    CrossingId stormSeasonCrossing() {
        return CrossingId.of("00000000-0000-4000-8000-000000000002");
    }
}
