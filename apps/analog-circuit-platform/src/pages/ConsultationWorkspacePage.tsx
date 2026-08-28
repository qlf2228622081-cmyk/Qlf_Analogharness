import { useSearchParams } from "react-router";
import { ConsultationWorkspace, type ConsultationWorkspaceCopy } from "../components/ConsultationWorkspace";
import { useLang, useT } from "../i18n/context";
import { resolveConsultationService } from "../lib/consultation";

export default function ConsultationWorkspacePage() {
  const [searchParams] = useSearchParams();
  const service = resolveConsultationService(searchParams.get("service"));
  const { lang, setLang } = useLang();
  const t = useT();

  const copy: ConsultationWorkspaceCopy = {
    brandName: t("融智芯"),
    brandSubtitle: t("模拟芯片设计服务平台"),
    back: t("返回服务详情"),
    myConsultations: t("我的咨询"),
    purchaseHistory: t("购买记录"),
    login: t("登录/注册"),
    currentConsultation: t("当前咨询"),
    notStarted: t("未开始"),
    emptyHint: t("请描述您的芯片设计需求"),
    intendedService: t("意向服务"),
    materialStatus: t("资料状态"),
    notSubmitted: t("未提交"),
    advisor: t("对接运营"),
    pendingAssignment: t("待分配"),
    inputPlaceholder: t("咨询功能暂未开放"),
    attachment: t("添加附件"),
    send: t("发送"),
  };

  return (
    <ConsultationWorkspace
      serviceTitle={t(service.title)}
      copy={copy}
      lang={lang}
      onLangChange={setLang}
    />
  );
}
