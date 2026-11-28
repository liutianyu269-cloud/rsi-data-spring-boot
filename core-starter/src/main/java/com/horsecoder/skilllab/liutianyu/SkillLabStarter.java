package com.horsecoder.skilllab.liutianyu;

import cc.eamon.open.flow.spring.scanner.FlowScan;
import com.horsecoder.common.whuTalent.core.flow.FlowEngineService;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

@Configuration
@EnableAutoConfiguration(excludeName = {
    "org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration",
    "org.springframework.boot.autoconfigure.data.redis.RedisAutoConfiguration",
    "org.springframework.boot.autoconfigure.data.redis.RedisRepositoriesAutoConfiguration",
    "com.alibaba.druid.spring.boot.autoconfigure.DruidDataSourceAutoConfigure"
})
@EnableDiscoveryClient
@FlowScan(flowPackages = "com.horsecoder.skilllab.liutianyu")
@Import({FlowEngineService.class, SkillLabController.class, SkillLabFlow.class,
    SkillLabV2Catalog.class, SkillLabV2Controller.class, SkillLabV2Engine.class, SkillLabV2Runner.class})
public class SkillLabStarter {
    public static void main(String[] args) {
        System.setProperty("spring.config.name", "liutianyu-skill-lab");
        SpringApplication.run(SkillLabStarter.class, args);
    }
}
