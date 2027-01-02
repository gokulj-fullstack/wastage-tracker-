import { requireOptionalNativeModule } from "expo";
type ScaleOcr = {
  readDisplay(
    uri: string,
    left: number,
    top: number,
    width: number,
    height: number,
  ): Promise<string>;
};
export default requireOptionalNativeModule<ScaleOcr>("ScaleOcr");
